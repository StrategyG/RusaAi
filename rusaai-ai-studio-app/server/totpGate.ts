// Gerbang Authenticator 1 pengguna untuk RusaAi.
// TOTP RFC 6238 (SHA-1, 6 digit, 30 detik, jendela ±1), verifikasi server-side.
// Tanpa dependensi eksternal. Secret hanya dari environment variable server:
//   RUSAAI_TOTP_SECRET_BASE32  secret TOTP (base32, hasil enrollment offline)
//   RUSAAI_SESSION_SECRET      secret penandatangan sesi (>= 32 karakter)
//   RUSAAI_RECOVERY_HASHES     daftar hash SHA-256 hex kode pemulihan, pisah koma
//   RUSAAI_COOKIE_INSECURE=1   HANYA untuk tes lokal http; jangan di produksi
// Bila env tidak lengkap, gerbang fail-closed (login 503, endpoint terlindungi 401).
import crypto from 'node:crypto';

const BASE32_ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';

export function base32Decode(input: string): Buffer {
  const clean = input.toUpperCase().replace(/[\s=-]/g, '');
  let bits = 0;
  let value = 0;
  const out: number[] = [];
  for (const ch of clean) {
    const idx = BASE32_ALPHABET.indexOf(ch);
    if (idx === -1) throw new Error('base32 tidak valid');
    value = (value << 5) | idx;
    bits += 5;
    if (bits >= 8) {
      out.push((value >>> (bits - 8)) & 0xff);
      bits -= 8;
    }
  }
  return Buffer.from(out);
}

export function base32Encode(buf: Buffer): string {
  let bits = 0;
  let value = 0;
  let out = '';
  for (const byte of buf) {
    value = (value << 8) | byte;
    bits += 8;
    while (bits >= 5) {
      out += BASE32_ALPHABET[(value >>> (bits - 5)) & 31];
      bits -= 5;
    }
  }
  if (bits > 0) out += BASE32_ALPHABET[(value << (5 - bits)) & 31];
  return out;
}

export function hotp(secret: Buffer, counter: number): string {
  const msg = Buffer.alloc(8);
  msg.writeBigUInt64BE(BigInt(counter));
  const digest = crypto.createHmac('sha1', secret).update(msg).digest();
  const offset = digest[digest.length - 1] & 0x0f;
  const binary =
    ((digest[offset] & 0x7f) << 24) |
    ((digest[offset + 1] & 0xff) << 16) |
    ((digest[offset + 2] & 0xff) << 8) |
    (digest[offset + 3] & 0xff);
  return String(binary % 1_000_000).padStart(6, '0');
}

function timingSafeEqualStr(a: string, b: string): boolean {
  const ba = Buffer.from(a);
  const bb = Buffer.from(b);
  if (ba.length !== bb.length) {
    crypto.timingSafeEqual(ba, ba);
    return false;
  }
  return crypto.timingSafeEqual(ba, bb);
}

// Mengembalikan counter yang cocok, atau null. Anti-replay: counter <= lastUsedCounter ditolak.
export function verifyTotp(
  secret: Buffer,
  code: string,
  nowMs: number,
  lastUsedCounter: number,
): number | null {
  if (!/^\d{6}$/.test(code)) return null;
  const current = Math.floor(nowMs / 30_000);
  let matched: number | null = null;
  for (const delta of [-1, 0, 1]) {
    const counter = current + delta;
    if (counter < 0) continue;
    // Bandingkan semua kandidat agar waktu tidak membocorkan posisi jendela.
    if (timingSafeEqualStr(hotp(secret, counter), code) && counter > lastUsedCounter) {
      matched = counter;
    }
  }
  return matched;
}

export interface TotpGateConfig {
  totpSecretBase32?: string;
  sessionSecret?: string;
  recoveryHashes?: string[];
  sessionTtlMs?: number;
  maxFails?: number;
  lockMs?: number;
  cookieSecure?: boolean;
  now?: () => number;
}

export function configFromEnv(env: Record<string, string | undefined>): TotpGateConfig {
  return {
    totpSecretBase32: env.RUSAAI_TOTP_SECRET_BASE32,
    sessionSecret: env.RUSAAI_SESSION_SECRET,
    recoveryHashes: (env.RUSAAI_RECOVERY_HASHES || '')
      .split(',')
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean),
    cookieSecure: env.RUSAAI_COOKIE_INSECURE !== '1',
  };
}

const COOKIE_NAME = 'rusaai_session';

export function createTotpGate(config: TotpGateConfig) {
  const now = config.now || (() => Date.now());
  const sessionTtlMs = config.sessionTtlMs ?? 12 * 60 * 60 * 1000;
  const maxFails = config.maxFails ?? 5;
  const lockMs = config.lockMs ?? 15 * 60 * 1000;

  let secret: Buffer | null = null;
  try {
    if (config.totpSecretBase32) {
      const decoded = base32Decode(config.totpSecretBase32);
      if (decoded.length >= 16) secret = decoded;
    }
  } catch {
    secret = null;
  }
  const sessionSecret =
    config.sessionSecret && config.sessionSecret.length >= 32
      ? config.sessionSecret
      : null;
  const configured = Boolean(secret && sessionSecret);
  const recoveryHashes = new Set(config.recoveryHashes || []);
  const usedRecoveryHashes = new Set<string>();

  let lastUsedCounter = -1;
  const failures = new Map<string, {count: number; lockedUntil: number}>();

  function sign(payloadB64: string): string {
    return crypto
      .createHmac('sha256', sessionSecret as string)
      .update(payloadB64)
      .digest('base64url');
  }

  function issueSessionCookie(): string {
    const iat = now();
    const payload = Buffer.from(
      JSON.stringify({sub: 'owner', iat, exp: iat + sessionTtlMs, jti: crypto.randomUUID()}),
    ).toString('base64url');
    const value = `${payload}.${sign(payload)}`;
    const attrs = [
      `${COOKIE_NAME}=${value}`,
      'Path=/',
      'HttpOnly',
      'SameSite=Lax',
      `Max-Age=${Math.floor(sessionTtlMs / 1000)}`,
    ];
    if (config.cookieSecure !== false) attrs.push('Secure');
    return attrs.join('; ');
  }

  function verifySessionCookie(cookieHeader: string | undefined): boolean {
    if (!configured || !cookieHeader) return false;
    const match = cookieHeader
      .split(';')
      .map((s) => s.trim())
      .find((s) => s.startsWith(`${COOKIE_NAME}=`));
    if (!match) return false;
    const value = match.slice(COOKIE_NAME.length + 1);
    const dot = value.lastIndexOf('.');
    if (dot <= 0) return false;
    const payload = value.slice(0, dot);
    const signature = value.slice(dot + 1);
    if (!timingSafeEqualStr(sign(payload), signature)) return false;
    try {
      const data = JSON.parse(Buffer.from(payload, 'base64url').toString('utf8'));
      return data.sub === 'owner' && typeof data.exp === 'number' && data.exp > now();
    } catch {
      return false;
    }
  }

  function clientKey(req: any): string {
    return String(req.ip || req.socket?.remoteAddress || 'unknown');
  }

  function isLocked(key: string): boolean {
    const rec = failures.get(key);
    return Boolean(rec && rec.lockedUntil > now());
  }

  function recordFailure(key: string): void {
    const rec = failures.get(key) || {count: 0, lockedUntil: 0};
    rec.count += 1;
    if (rec.count >= maxFails) {
      rec.lockedUntil = now() + lockMs;
      rec.count = 0;
    }
    failures.set(key, rec);
    // Batas memori: kunci global ikut dihitung lewat kunci 'global'.
    if (key !== 'global') recordFailureGlobal();
  }
  function recordFailureGlobal(): void {
    const rec = failures.get('global') || {count: 0, lockedUntil: 0};
    rec.count += 1;
    if (rec.count >= maxFails * 4) {
      rec.lockedUntil = now() + lockMs;
      rec.count = 0;
    }
    failures.set('global', rec);
  }

  function sendJson(res: any, status: number, body: unknown): void {
    res.statusCode = status;
    res.setHeader('Content-Type', 'application/json');
    res.setHeader('Cache-Control', 'no-store');
    res.end(JSON.stringify(body));
  }

  // POST /api/auth/totp/login  body: {code: "123456"} atau {code: "XXXX-XXXX-XXXX"}
  function loginHandler(req: any, res: any): void {
    if (!configured) {
      sendJson(res, 503, {ok: false, error: {code: 'AUTH_UNAVAILABLE', message: 'Login belum dikonfigurasi.'}});
      return;
    }
    const key = clientKey(req);
    if (isLocked(key) || isLocked('global')) {
      res.setHeader('Retry-After', String(Math.ceil(lockMs / 1000)));
      sendJson(res, 429, {ok: false, error: {code: 'LOCKED', message: 'Terlalu banyak percobaan. Coba lagi nanti.'}});
      return;
    }
    const raw = typeof req.body?.code === 'string' ? req.body.code.trim() : '';
    let accepted = false;

    if (/^\d{6}$/.test(raw)) {
      const counter = verifyTotp(secret as Buffer, raw, now(), lastUsedCounter);
      if (counter !== null) {
        lastUsedCounter = counter;
        accepted = true;
      }
    } else if (/^[A-Za-z0-9]{4}-[A-Za-z0-9]{4}-[A-Za-z0-9]{4}$/.test(raw)) {
      const hash = crypto.createHash('sha256').update(raw.toUpperCase()).digest('hex');
      // Bandingkan ke semua hash agar tidak membocorkan posisi.
      let found = false;
      for (const h of recoveryHashes) {
        if (timingSafeEqualStr(h, hash)) found = true;
      }
      if (found && !usedRecoveryHashes.has(hash)) {
        usedRecoveryHashes.add(hash);
        accepted = true;
      }
    }

    if (!accepted) {
      recordFailure(key);
      sendJson(res, 401, {ok: false, error: {code: 'INVALID_CODE', message: 'Kode tidak valid.'}});
      return;
    }
    failures.delete(key);
    res.setHeader('Set-Cookie', issueSessionCookie());
    sendJson(res, 200, {ok: true});
  }

  function logoutHandler(_req: any, res: any): void {
    const attrs = [`${COOKIE_NAME}=`, 'Path=/', 'HttpOnly', 'SameSite=Lax', 'Max-Age=0'];
    if (config.cookieSecure !== false) attrs.push('Secure');
    res.setHeader('Set-Cookie', attrs.join('; '));
    sendJson(res, 200, {ok: true});
  }

  function sessionHandler(req: any, res: any): void {
    sendJson(res, 200, {
      ok: true,
      configured,
      authenticated: verifySessionCookie(req.headers?.cookie),
    });
  }

  // Middleware Express-compat: lanjut hanya bila sesi TOTP sah.
  function requireSession(req: any, res: any, next: () => void): void {
    if (verifySessionCookie(req.headers?.cookie)) {
      req.authUid = 'owner';
      next();
      return;
    }
    sendJson(res, 401, {ok: false, error: {code: 'UNAUTHORIZED', message: 'Sesi login diperlukan.'}});
  }

  return {
    configured,
    loginHandler,
    logoutHandler,
    sessionHandler,
    requireSession,
    verifySessionCookie,
  };
}

export const GATE_PAGE_HTML = `<!doctype html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RusaAi — Masuk</title>
<style>body{font-family:system-ui,sans-serif;background:#0a0a0a;color:#fff;display:grid;place-items:center;min-height:100dvh;margin:0}
main{width:min(92vw,360px)}h1{font-size:1.4rem}label{display:block;margin:1rem 0 .4rem;color:#ccc}
input{width:100%;box-sizing:border-box;font-size:1.6rem;letter-spacing:.35em;text-align:center;padding:.7rem;border-radius:.6rem;border:1px solid #444;background:#171717;color:#fff}
button{width:100%;margin-top:1rem;padding:.85rem;font-size:1rem;border:0;border-radius:.6rem;background:#14b8a6;color:#04211d;font-weight:700}
p.err{color:#f87171;min-height:1.2em}</style></head>
<body><main><h1>RusaAi</h1>
<form id="f"><label for="code">Kode Authenticator</label>
<input id="code" name="code" inputmode="numeric" autocomplete="one-time-code"
 pattern="[0-9]{6}" maxlength="6" required autofocus>
<p class="err" id="err" role="alert"></p><button type="submit">Masuk</button></form>
<script>
document.getElementById('f').addEventListener('submit', async (e) => {
  e.preventDefault();
  const err = document.getElementById('err'); err.textContent = '';
  const code = document.getElementById('code').value.trim();
  const r = await fetch('/api/auth/totp/login', {method:'POST',
    headers:{'Content-Type':'application/json'}, body: JSON.stringify({code})});
  if (r.ok) { location.href = '/'; return; }
  err.textContent = r.status === 429
    ? 'Terlalu banyak percobaan. Coba lagi nanti.' : 'Kode tidak valid.';
});
</script></main></body></html>`;
