import type {
  HealthStatusItem,
  PolicyResult,
  RoutingResult,
  TaskStatus,
  Worker,
  WorkerTask,
} from '../types/rusa';
import {getFirebaseIdToken} from './firebase';

export type BackendConnectionState = 'checking' | 'connected' | 'offline';
export type FirestoreSyncState = 'signed-out' | 'connecting' | 'connected' | 'error';
export type AuthUiState = 'signed-out' | 'signing-in' | 'signed-in' | 'error';

/**
 * Anti-false-claim backend badge mode:
 * - 'permanent': ONLY after write-read probe to Firestore succeeded & matched
 * - 'syncing': currently syncing / probing
 * - 'preview': backend reachable in temporary memory mode (or signed out)
 * - 'offline': offline / fallback localStorage
 */
export type BackendDisplayMode = 'permanent' | 'preview' | 'syncing' | 'offline';

export function resolveBackendDisplayMode(params: {
  isOnline: boolean;
  probeVerified: boolean;
  isSyncing: boolean;
  backendStatus: BackendConnectionState;
  firestoreStatus: FirestoreSyncState;
}): BackendDisplayMode {
  if (!params.isOnline) {
    return 'offline';
  }
  if (params.firestoreStatus === 'connecting') {
    return 'syncing';
  }
  if (params.probeVerified && params.firestoreStatus === 'connected') {
    return 'permanent';
  }
  if (params.backendStatus === 'checking') {
    return 'syncing';
  }
  if (params.backendStatus === 'offline') {
    return 'offline';
  }
  if (params.isSyncing) {
    return 'syncing';
  }
  return 'preview';
}

export function getBackendChipLabel(mode: BackendDisplayMode): string {
  switch (mode) {
    case 'permanent':
      return 'Backend SIAP — Firestore permanen';
    case 'syncing':
      return 'Menyinkronkan…';
    case 'preview':
      return 'Backend SIAP (pratinjau)';
    case 'offline':
      return 'Offline — tersimpan lokal (fallback)';
  }
}

export interface BackendHealthResponse {
  ok: true;
  checkedAt: string;
  backend: {
    status: 'SIAP';
    label: string;
    storageMode: 'memory' | 'firestore-rest';
    storageLabel: string;
    tokenVerificationEnabled?: boolean;
    firestoreConfigured?: boolean;
    firestoreRegion?: string;
    firestoreAuthMode?: 'user-id-token-rest' | 'memory';
    adminSdkForFirestore?: boolean;
    serverDirectFirestore?: boolean;
    firestoreNote?: string;
  };
  components: HealthStatusItem[];
}

export interface BackendTasksResponse {
  ok: true;
  storageMode: 'memory' | 'firestore-rest';
  storageLabel: string;
  limit?: number;
  hasMore?: boolean;
  tasks: (WorkerTask & {result?: string})[];
}

export interface BackendWorkersResponse {
  ok: true;
  storageMode: 'memory' | 'firestore-rest';
  storageLabel: string;
  maxActive: number;
  activeCount: number;
  limit?: number;
  workers: Worker[];
}

export interface BackendMcpResponse {
  ok: true;
  verified: boolean;
  note: string;
  plugins: {
    id: string;
    name: string;
    verificationStatus: 'NOT VERIFIED';
    connected: boolean;
    detail: string;
  }[];
}

export interface BackendModeFlowResponse {
  ok: true;
  name: string;
  verificationStatus: 'NOT VERIFIED';
  connected: boolean;
  detail: string;
}

export interface BackendReasoningResponse {
  ok: false;
  blocked: true;
  status: 'BLOCKED';
  reasonCode: string;
  message: string;
}

export interface ApiCallResult<T> {
  reachable: boolean;
  ok: boolean;
  status: number;
  data?: T;
  errorCode?: string;
  errorMessage?: string;
}

const DEFAULT_TIMEOUT_MS = 6000;

async function apiFetch<T>(
  path: string,
  options: RequestInit & {requireAuth?: boolean; idempotencyKey?: string} = {},
): Promise<ApiCallResult<T>> {
  const {requireAuth = true, idempotencyKey, ...fetchOpts} = options;
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((fetchOpts.headers as Record<string, string>) || {}),
  };

  if (requireAuth) {
    const token = await getFirebaseIdToken();
    if (!token) {
      return {
        reachable: true,
        ok: false,
        status: 401,
        errorCode: 'UNAUTHORIZED',
        errorMessage: 'Masuk Google diperlukan untuk menyinkronkan ke backend.',
      };
    }
    headers.Authorization = `Bearer ${token}`;
  }

  if (idempotencyKey) {
    headers['Idempotency-Key'] = idempotencyKey;
  }

  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), DEFAULT_TIMEOUT_MS);

  try {
    const res = await fetch(path, {
      ...fetchOpts,
      credentials: 'same-origin',
      headers,
      signal: controller.signal,
    });

    const json = (await res.json().catch(() => null)) as
      | (T & {error?: {code?: string; message?: string}})
      | null;

    if (!res.ok) {
      return {
        reachable: true,
        ok: false,
        status: res.status,
        errorCode: json?.error?.code,
        errorMessage: json?.error?.message || `Permintaan gagal (HTTP ${res.status}).`,
      };
    }

    if (!json) {
      return {
        reachable: true,
        ok: false,
        status: res.status,
        errorMessage: 'Respons server bukan JSON yang valid.',
      };
    }

    return {
      reachable: true,
      ok: true,
      status: res.status,
      data: json,
    };
  } catch {
    return {
      reachable: false,
      ok: false,
      status: 0,
      errorMessage: 'Backend tidak terhubung.',
    };
  } finally {
    window.clearTimeout(timeout);
  }
}

export function fetchBackendHealth() {
  return apiFetch<BackendHealthResponse>('/api/health', {
    method: 'GET',
    requireAuth: false,
  });
}

export function fetchBackendTasks(limit = 50) {
  const safeLimit = Math.max(1, Math.min(limit, 50));
  return apiFetch<BackendTasksResponse>(`/api/tasks?limit=${safeLimit}`, {
    method: 'GET',
  });
}

export function createBackendTask(
  payload: {
    title: string;
    workerId?: string;
    workerName?: string;
    isProductionHandoff?: boolean;
    result?: string;
  },
  idempotencyKey: string,
) {
  return apiFetch<{
    ok: true;
    idempotentReplay?: boolean;
    storageMode: 'memory' | 'firestore-rest';
    storageLabel: string;
    routing: RoutingResult;
    task: WorkerTask & {result?: string};
  }>('/api/tasks', {
    method: 'POST',
    idempotencyKey,
    body: JSON.stringify(payload),
  });
}

export function patchBackendTask(
  id: string,
  payload: {
    title?: string;
    status?: TaskStatus;
    reason?: string;
    result?: string;
    qcStatus?: 'belum-perlu' | 'menunggu-qc' | 'lolos' | 'ditolak';
    qcWorkerId?: string;
    qcEvidence?: string;
  },
) {
  return apiFetch<{
    ok: true;
    storageMode: 'memory' | 'firestore-rest';
    storageLabel: string;
    task: WorkerTask & {result?: string};
  }>(`/api/tasks/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export function deleteBackendTask(id: string) {
  return apiFetch<{
    ok: true;
    softDeleted?: boolean;
    deletedId: string;
    deletedAt?: string;
  }>(`/api/tasks/${encodeURIComponent(id)}`, {
    method: 'DELETE',
  });
}

export function fetchBackendWorkers(limit = 50) {
  const safeLimit = Math.max(1, Math.min(limit, 50));
  return apiFetch<BackendWorkersResponse>(`/api/workers?limit=${safeLimit}`, {
    method: 'GET',
  });
}

export function decideBackendRoute(input: string, tool = '') {
  return apiFetch<{ok: true; source: string; routing: RoutingResult}>(
    '/api/routing/decide',
    {
      method: 'POST',
      body: JSON.stringify({input, tool}),
    },
  );
}

export function evaluateBackendPolicy(action: string, tool = '') {
  return apiFetch<{ok: true; source: string; policy: PolicyResult}>(
    '/api/policy/evaluate',
    {
      method: 'POST',
      body: JSON.stringify({action, tool}),
    },
  );
}

export function fetchBackendMcpStatus() {
  return apiFetch<BackendMcpResponse>('/api/mcp/status', {method: 'GET'});
}

export function fetchBackendModeFlowStatus() {
  return apiFetch<BackendModeFlowResponse>('/api/mode-flow/status', {
    method: 'GET',
  });
}

export function requestBackendReasoning(prompt: string) {
  return apiFetch<BackendReasoningResponse>('/api/reasoning', {
    method: 'POST',
    body: JSON.stringify({prompt}),
  });
}
