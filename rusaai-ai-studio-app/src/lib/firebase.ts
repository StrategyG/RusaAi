import {initializeApp, getApp, getApps} from 'firebase/app';
import {
  getAuth,
  getRedirectResult,
  GoogleAuthProvider,
  signInWithPopup,
  signInWithRedirect,
  signOut,
} from 'firebase/auth';
import {
  deleteDoc,
  doc,
  getDocFromServer,
  getFirestore,
  serverTimestamp,
  setDoc,
} from 'firebase/firestore';
import firebaseConfig from '../../firebase-applet-config.json';

const app = getApps().length ? getApp() : initializeApp(firebaseConfig);

export const db = getFirestore(app, firebaseConfig.firestoreDatabaseId);
export const auth = getAuth(app);
export const googleProvider = new GoogleAuthProvider();
googleProvider.setCustomParameters({prompt: 'select_account'});
export {firebaseConfig};

export enum OperationType {
  CREATE = 'create',
  UPDATE = 'update',
  DELETE = 'delete',
  LIST = 'list',
  GET = 'get',
  WRITE = 'write',
}

export interface FirestoreErrorInfo {
  error: string;
  operationType: OperationType;
  path: string | null;
  authInfo: {
    userId?: string | null;
    email?: string | null;
    emailVerified?: boolean | null;
    isAnonymous?: boolean | null;
    tenantId?: string | null;
    providerInfo?: {
      providerId?: string | null;
      email?: string | null;
    }[];
  };
}

export function isQuotaExhaustedError(error: unknown): boolean {
  const msg = error instanceof Error ? error.message : String(error);
  const lower = msg.toLowerCase();
  return (
    lower.includes('resource-exhausted') ||
    lower.includes('quota') ||
    lower.includes('exceeded')
  );
}

export function formatHumanAuthError(error: unknown): string {
  const code =
    typeof error === 'object' && error !== null && 'code' in error
      ? String((error as {code?: unknown}).code || '')
      : '';
  switch (code) {
    case 'auth/popup-closed-by-user':
      return 'Jendela masuk Google ditutup sebelum selesai. Tekan Coba Lagi bila ingin masuk.';
    case 'auth/cancelled-popup-request':
      return 'Permintaan masuk sebelumnya dibatalkan. Silakan tekan Coba Lagi.';
    case 'auth/popup-blocked':
      return 'Popup browser diblokir. Mengalihkan ke halaman masuk Google...';
    case 'auth/network-request-failed':
      return 'Koneksi jaringan terganggu saat masuk Google. Periksa internet Anda lalu Coba Lagi.';
    case 'auth/unauthorized-domain':
      return 'Domain pratinjau ini belum diizinkan pada konfigurasi Firebase Auth.';
    default:
      return 'Gagal masuk dengan Google. Aplikasi tetap dapat dipakai secara lokal — silakan Coba Lagi.';
  }
}

export function handleFirestoreError(
  error: unknown,
  operationType: OperationType,
  path: string | null,
): never {
  const errInfo: FirestoreErrorInfo = {
    error: error instanceof Error ? error.message : String(error),
    authInfo: {
      userId: auth.currentUser?.uid,
      email: auth.currentUser?.email,
      emailVerified: auth.currentUser?.emailVerified,
      isAnonymous: auth.currentUser?.isAnonymous,
      tenantId: auth.currentUser?.tenantId,
      providerInfo:
        auth.currentUser?.providerData?.map((provider) => ({
          providerId: provider.providerId,
          email: provider.email,
        })) || [],
    },
    operationType,
    path,
  };
  console.error('Firestore Error: ', JSON.stringify(errInfo));
  throw new Error(JSON.stringify(errInfo));
}

export async function getFirebaseIdToken(forceRefresh = false): Promise<string | null> {
  const user = auth.currentUser;
  if (!user) return null;
  try {
    return await user.getIdToken(forceRefresh);
  } catch {
    return null;
  }
}

export async function signInWithGoogle(): Promise<{
  redirected: boolean;
}> {
  try {
    await signInWithPopup(auth, googleProvider);
    return {redirected: false};
  } catch (error) {
    const code =
      typeof error === 'object' && error !== null && 'code' in error
        ? String((error as {code?: unknown}).code || '')
        : '';
    if (
      code === 'auth/popup-blocked' ||
      code === 'auth/operation-not-supported-in-this-browser'
    ) {
      await signInWithRedirect(auth, googleProvider);
      return {redirected: true};
    }
    throw error;
  }
}

export async function consumeGoogleRedirectResult(): Promise<{
  errorMessage?: string;
}> {
  try {
    await getRedirectResult(auth);
    return {};
  } catch (error) {
    return {errorMessage: formatHumanAuthError(error)};
  }
}

export async function signOutFirebase() {
  return signOut(auth);
}

/**
 * Live write-read verification probe against Cloud Firestore server.
 * "Backend SIAP — Firestore permanen" may ONLY be displayed after this returns verified: true.
 */
export async function runFirestorePersistenceProbe(
  uid: string,
  timeoutMs = 10_000,
): Promise<{
  verified: boolean;
  latencyMs?: number;
  quotaExhausted?: boolean;
  errorMessage?: string;
}> {
  const startedAt = Date.now();
  const nonce = `p-${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;
  const probeId = `probe-${uid.slice(0, 12)}-${Date.now()}`;
  const probeRef = doc(db, 'probes', probeId);

  const runProbe = async () => {
    await setDoc(probeRef, {
      ownerUid: uid,
      nonce,
      createdAt: serverTimestamp(),
    });
    const snap = await getDocFromServer(probeRef);
    const data = snap.data();
    const matched =
      snap.exists() &&
      data?.ownerUid === uid &&
      data?.nonce === nonce;

    // Best-effort cleanup of probe document
    void deleteDoc(probeRef).catch(() => {});

    if (!matched) {
      return {
        verified: false,
        errorMessage: 'Data probe tidak terbaca kembali dengan cocok dari server Firestore.',
      };
    }
    return {
      verified: true,
      latencyMs: Date.now() - startedAt,
    };
  };

  let timer: number | undefined;
  try {
    const result = await Promise.race([
      runProbe(),
      new Promise<never>((_, reject) => {
        timer = window.setTimeout(
          () => reject(new Error('Probe Firestore melewati batas waktu 10 detik.')),
          timeoutMs,
        );
      }),
    ]);
    return result;
  } catch (error) {
    const quotaExhausted = isQuotaExhaustedError(error);
    return {
      verified: false,
      quotaExhausted,
      errorMessage: quotaExhausted
        ? 'Kuota gratis Firestore tercapai sementara. Data Anda tetap aman tersimpan di lokal.'
        : error instanceof Error
          ? error.message
          : 'Probe tulis-baca Firestore gagal.',
    };
  } finally {
    if (timer) window.clearTimeout(timer);
  }
}
