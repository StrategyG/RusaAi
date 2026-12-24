import {decodeProtectedHeader, importX509, jwtVerify} from 'jose';

export const FIREBASE_SECURETOKEN_CERTS_URL =
  'https://www.googleapis.com/robot/v1/metadata/x509/securetoken@system.gserviceaccount.com';
const CERT_FETCH_TIMEOUT_MS = 6_000;
const MIN_CACHE_MS = 1_000;
const MAX_CACHE_MS = 24 * 60 * 60 * 1000;
export const MAX_CLOCK_SKEW_SECONDS = 60;

export interface VerifiedFirebaseToken {
  uid: string;
  email?: string;
  emailVerified: true;
  signInProvider: 'google.com';
  authTime: number;
  iat: number;
  exp: number;
}

export class TokenVerificationError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'TokenVerificationError';
  }
}

interface CertCache {
  certs: Record<string, string>;
  keyObjects: Map<string, Awaited<ReturnType<typeof importX509>>>;
  expiresAt: number;
}

let certCache: CertCache | null = null;
let inflightCertFetch: Promise<CertCache> | null = null;

function parseMaxAgeMs(cacheControl: string | null): number {
  if (!cacheControl) return 0; // Respect Cache-Control strictly; no max-age => don't cache stale
  const match = /(?:^|,)\s*max-age=(\d+)/i.exec(cacheControl);
  if (!match) return 0;
  const seconds = Number.parseInt(match[1], 10);
  if (!Number.isFinite(seconds) || seconds <= 0) return 0;
  return Math.max(MIN_CACHE_MS, Math.min(seconds * 1000, MAX_CACHE_MS));
}

async function fetchGoogleSigningCerts(
  forceRefresh = false,
): Promise<CertCache> {
  const now = Date.now();
  if (!forceRefresh && certCache && now < certCache.expiresAt) {
    return certCache;
  }
  if (inflightCertFetch && !forceRefresh) {
    return inflightCertFetch;
  }

  const doFetch = async (): Promise<CertCache> => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), CERT_FETCH_TIMEOUT_MS);
    try {
      const res = await fetch(FIREBASE_SECURETOKEN_CERTS_URL, {
        method: 'GET',
        signal: controller.signal,
      });
      if (!res.ok) {
        // Fail-closed: never fall back to expired/stale keys
        certCache = null;
        throw new TokenVerificationError(
          'Gagal memuat sertifikat penandatanganan Firebase Secure Token.',
        );
      }
      const data = (await res.json()) as unknown;
      if (!data || typeof data !== 'object' || Array.isArray(data)) {
        certCache = null;
        throw new TokenVerificationError(
          'Format sertifikat penandatanganan Firebase tidak valid.',
        );
      }
      const certs: Record<string, string> = {};
      for (const [kid, pem] of Object.entries(data as Record<string, unknown>)) {
        if (typeof pem === 'string' && pem.includes('BEGIN CERTIFICATE')) {
          certs[kid] = pem;
        }
      }
      if (Object.keys(certs).length === 0) {
        certCache = null;
        throw new TokenVerificationError(
          'Daftar sertifikat penandatanganan Firebase kosong.',
        );
      }
      const ttlMs = parseMaxAgeMs(res.headers.get('cache-control'));
      const fresh: CertCache = {
        certs,
        keyObjects: new Map(),
        expiresAt: ttlMs > 0 ? Date.now() + ttlMs : 0,
      };
      certCache = ttlMs > 0 ? fresh : null;
      return fresh;
    } catch (err) {
      if (err instanceof TokenVerificationError) throw err;
      certCache = null;
      throw new TokenVerificationError(
        'Sertifikat penandatanganan Firebase tidak dapat dijangkau (fail-closed).',
      );
    } finally {
      clearTimeout(timer);
      inflightCertFetch = null;
    }
  };

  inflightCertFetch = doFetch();
  return inflightCertFetch;
}

async function getImportedPublicKey(
  cache: CertCache,
  kid: string,
): Promise<Awaited<ReturnType<typeof importX509>> | null> {
  const pem = cache.certs[kid];
  if (!pem) return null;
  const cachedKey = cache.keyObjects.get(kid);
  if (cachedKey) return cachedKey;
  const imported = await importX509(pem, 'RS256');
  cache.keyObjects.set(kid, imported);
  return imported;
}

/**
 * Verifies a Firebase ID token strictly with `jose` against Google's official
 * Firebase Secure Token X.509 signing certificates (NOT OAuth tokeninfo).
 *
 * Zero Admin SDK, zero IAM, zero service account. Never logs the token.
 * Enforces:
 * - JWT RS256 exact algorithm & non-empty kid header
 * - Unknown kid refreshes certs ONCE, then rejects (fail-closed)
 * - Cache strictly follows HTTP Cache-Control max-age; fetch error without valid cache fails closed
 * - iss === https://securetoken.google.com/{projectId}
 * - aud === {projectId} (exact string match, from trusted server config)
 * - exp, iat, auth_time required finite numbers with max 60s clock skew
 * - sub required non-empty UID (<= 128 chars); UID taken strictly from sub
 * - firebase.sign_in_provider === "google.com"
 * - email_verified === true (boolean)
 */
export async function verifyFirebaseIdToken(
  token: string,
  projectId: string,
): Promise<VerifiedFirebaseToken> {
  if (!projectId) {
    throw new TokenVerificationError(
      'Konfigurasi projectId server tidak tersedia (fail-closed).',
    );
  }
  const parts = token.split('.');
  if (parts.length !== 3 || parts.some((p) => p.length === 0)) {
    throw new TokenVerificationError('Format JWT Firebase tidak valid.');
  }

  let protectedHeader: ReturnType<typeof decodeProtectedHeader>;
  try {
    protectedHeader = decodeProtectedHeader(token);
  } catch {
    throw new TokenVerificationError('Header JWT Firebase tidak dapat dibaca.');
  }

  if (protectedHeader.alg !== 'RS256') {
    throw new TokenVerificationError('Algoritma JWT wajib RS256.');
  }
  const kid =
    typeof protectedHeader.kid === 'string' ? protectedHeader.kid.trim() : '';
  if (!kid) {
    throw new TokenVerificationError('Header kid tidak ditemukan pada token.');
  }

  let cache = await fetchGoogleSigningCerts(false);
  let publicKey = await getImportedPublicKey(cache, kid);
  if (!publicKey) {
    // Unknown kid: refresh signing certs exactly ONCE, then reject if still missing
    cache = await fetchGoogleSigningCerts(true);
    publicKey = await getImportedPublicKey(cache, kid);
  }
  if (!publicKey) {
    throw new TokenVerificationError(
      'kid token tidak ditemukan pada sertifikat Firebase Secure Token.',
    );
  }

  const expectedIssuer = `https://securetoken.google.com/${projectId}`;
  let payload: Record<string, unknown>;
  try {
    const verified = await jwtVerify(token, publicKey, {
      algorithms: ['RS256'],
      issuer: expectedIssuer,
      audience: projectId,
      clockTolerance: MAX_CLOCK_SKEW_SECONDS,
    });
    payload = verified.payload as Record<string, unknown>;
  } catch {
    throw new TokenVerificationError(
      'Tanda tangan atau klaim dasar JWT Firebase tidak valid.',
    );
  }

  // Exact string checks (reject unexpected aud array)
  if (payload.iss !== expectedIssuer) {
    throw new TokenVerificationError('Issuer token tidak cocok.');
  }
  if (typeof payload.aud !== 'string' || payload.aud !== projectId) {
    throw new TokenVerificationError('Audience token tidak cocok dengan project.');
  }

  const nowSec = Math.floor(Date.now() / 1000);
  const exp = typeof payload.exp === 'number' ? payload.exp : NaN;
  const iat = typeof payload.iat === 'number' ? payload.iat : NaN;
  const authTime =
    typeof payload.auth_time === 'number' ? payload.auth_time : NaN;

  if (!Number.isFinite(exp) || exp + MAX_CLOCK_SKEW_SECONDS <= nowSec) {
    throw new TokenVerificationError('Token Firebase sudah kedaluwarsa.');
  }
  if (!Number.isFinite(iat) || iat > nowSec + MAX_CLOCK_SKEW_SECONDS) {
    throw new TokenVerificationError('Waktu terbit token (iat) tidak sah.');
  }
  if (!Number.isFinite(authTime) || authTime > nowSec + MAX_CLOCK_SKEW_SECONDS) {
    throw new TokenVerificationError('Klaim auth_time wajib ada dan sah.');
  }

  const sub = typeof payload.sub === 'string' ? payload.sub.trim() : '';
  if (!sub || sub.length > 128) {
    throw new TokenVerificationError('Klaim sub (UID) wajib ada dan valid.');
  }

  if (payload.email_verified !== true) {
    throw new TokenVerificationError(
      'Email pada token harus terverifikasi (email_verified === true).',
    );
  }

  const firebaseClaim = payload.firebase;
  const signInProvider =
    firebaseClaim &&
    typeof firebaseClaim === 'object' &&
    !Array.isArray(firebaseClaim) &&
    'sign_in_provider' in firebaseClaim
      ? (firebaseClaim as {sign_in_provider?: unknown}).sign_in_provider
      : undefined;

  if (signInProvider !== 'google.com') {
    throw new TokenVerificationError(
      'Token wajib berasal dari sign_in_provider google.com.',
    );
  }

  return {
    uid: sub,
    ...(typeof payload.email === 'string' ? {email: payload.email} : {}),
    emailVerified: true,
    signInProvider: 'google.com',
    authTime,
    iat,
    exp,
  };
}
