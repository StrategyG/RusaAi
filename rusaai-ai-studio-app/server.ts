import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import express, {
  type NextFunction,
  type Request,
  type Response,
} from 'express';
import {verifyFirebaseIdToken} from './server/verifyFirebaseToken.ts';
import {
  configFromEnv,
  createTotpGate,
  GATE_PAGE_HTML,
} from './server/totpGate.ts';
import {evaluateExternalAction} from './server/actionBroker.ts';
import {
  evaluatePolicy,
  HONEST_LABELS,
  isProductionTask,
  MAX_ACTIVE_WORKERS,
  routeTask,
} from './src/lib/engine.ts';
import {
  canTransitionTaskStatus,
  getAllowedNextStatuses,
  isTerminalTaskStatus,
  VALID_TASK_STATUSES,
} from './src/lib/taskState.ts';
import type {TaskStatus} from './src/types/rusa.ts';
import {
  FirestoreRestError,
  FirestoreRestTaskStore,
} from './server/firestoreRest.ts';
import {
  createTaskStore,
  MAX_PAGE_SIZE,
  type TaskStoreAdapter,
} from './server/storage.ts';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const PORT = Number(process.env.PORT || 3000);
const isProduction = process.env.NODE_ENV === 'production';

let firebaseMeta: {
  projectId?: string;
  firestoreDatabaseId?: string;
} = {};
try {
  const cfgPath = path.resolve(__dirname, 'firebase-applet-config.json');
  if (fs.existsSync(cfgPath)) {
    const parsed = JSON.parse(fs.readFileSync(cfgPath, 'utf8')) as {
      projectId?: string;
      firestoreDatabaseId?: string;
    };
    firebaseMeta = {
      projectId: parsed.projectId,
      firestoreDatabaseId: parsed.firestoreDatabaseId,
    };
  }
} catch {
  firebaseMeta = {};
}

// Pure Google public-cert token verification (zero Admin SDK, zero IAM / service account).
const tokenProjectId = firebaseMeta.projectId || '';

// V6.1 Starter Tier compatibility:
// Firestore NEVER uses Firebase Admin SDK (no IAM / service account required).
// Every Firestore operation uses Firestore REST API v1 forwarding the caller's
// verified Firebase ID token so firestore.rules strictly apply.
const store: TaskStoreAdapter =
  firebaseMeta.projectId && firebaseMeta.firestoreDatabaseId
    ? new FirestoreRestTaskStore(
        firebaseMeta.projectId,
        firebaseMeta.firestoreDatabaseId,
      )
    : createTaskStore();

const ALLOWED_TASK_STATUSES: ReadonlySet<TaskStatus> = new Set(VALID_TASK_STATUSES);
const ALLOWED_QC_STATUSES: ReadonlySet<
  'belum-perlu' | 'menunggu-qc' | 'lolos' | 'ditolak'
> = new Set(['belum-perlu', 'menunggu-qc', 'lolos', 'ditolak']);

const SAFE_ID_REGEX = /^[a-zA-Z0-9_-]{1,128}$/;
const SAFE_IDEM_KEY_REGEX = /^[a-zA-Z0-9_:\-.]{1,128}$/;
const MAX_TITLE_LEN = 240;
const MAX_TEXT_LEN = 1200;
const MAX_REASON_LEN = 500;
const MAX_TOOL_LEN = 120;

const RATE_LIMIT_WINDOW_MS = 60_000;
const RATE_LIMIT_MAX_PER_USER = 100;
const MAX_RATE_KEYS = 4000;
const rateBuckets = new Map<string, {count: number; resetAt: number}>();

interface AuthedRequest extends Request {
  authUid?: string;
  idToken?: string;
}

function handleRouteError(res: Response, err: unknown): void {
  if (err instanceof FirestoreRestError) {
    sendError(res, err.httpStatus, err.code, err.message);
    return;
  }
  sendError(
    res,
    500,
    'INTERNAL_ERROR',
    'Terjadi kesalahan internal saat memproses permintaan backend.',
  );
}

function asyncRoute(
  fn: (req: AuthedRequest, res: Response) => Promise<void>,
): (req: Request, res: Response) => void {
  return (req, res) => {
    void fn(req as AuthedRequest, res).catch((err) => handleRouteError(res, err));
  };
}

function sendError(
  res: Response,
  status: number,
  code: string,
  message: string,
): void {
  res.status(status).json({
    ok: false,
    error: {code, message},
  });
}

function getClientIp(req: Request): string {
  return req.ip || req.socket.remoteAddress || 'unknown';
}

function checkRateLimit(key: string, res: Response): boolean {
  const now = Date.now();
  const current = rateBuckets.get(key);
  if (!current || now >= current.resetAt) {
    if (rateBuckets.size >= MAX_RATE_KEYS) {
      for (const [k, bucket] of rateBuckets.entries()) {
        if (now >= bucket.resetAt) rateBuckets.delete(k);
      }
      if (rateBuckets.size >= MAX_RATE_KEYS) {
        rateBuckets.clear();
      }
    }
    rateBuckets.set(key, {count: 1, resetAt: now + RATE_LIMIT_WINDOW_MS});
    return true;
  }
  current.count += 1;
  if (current.count > RATE_LIMIT_MAX_PER_USER) {
    const retrySec = Math.max(1, Math.ceil((current.resetAt - now) / 1000));
    res.setHeader('Retry-After', String(retrySec));
    sendError(
      res,
      429,
      'RATE_LIMITED',
      'Terlalu banyak permintaan dalam satu menit. Coba lagi sebentar lagi.',
    );
    return false;
  }
  return true;
}

function getExpectedHost(req: Request): string | null {
  const fwd = req.headers['x-forwarded-host'];
  const raw = Array.isArray(fwd) ? fwd[0] : fwd || req.headers.host;
  if (!raw || typeof raw !== 'string') return null;
  return raw.split(',')[0].trim().toLowerCase();
}

function isSameOrigin(req: Request): boolean {
  const origin = req.headers.origin;
  if (!origin) return true;
  try {
    const parsed = new URL(origin);
    const expectedHost = getExpectedHost(req);
    if (!expectedHost) return false;
    return parsed.host.toLowerCase() === expectedHost;
  } catch {
    return false;
  }
}

function sanitizeString(value: unknown, maxLen: number): string | null {
  if (typeof value !== 'string') return null;
  const trimmed = value.trim();
  if (trimmed.length > maxLen) return null;
  return trimmed;
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function parsePageLimit(raw: unknown): number {
  const num = typeof raw === 'string' ? Number.parseInt(raw, 10) : NaN;
  if (!Number.isFinite(num) || num <= 0) return MAX_PAGE_SIZE;
  return Math.min(num, MAX_PAGE_SIZE);
}

function hashPayload(payload: Record<string, unknown>): string {
  const canonical = JSON.stringify({
    title: payload.title ?? '',
    workerId: payload.workerId ?? '',
    workerName: payload.workerName ?? '',
    isProductionHandoff: Boolean(payload.isProductionHandoff),
    result: payload.result ?? '',
  });
  return crypto.createHash('sha256').update(canonical).digest('hex');
}

async function requireFirebaseAuth(
  req: AuthedRequest,
  res: Response,
  next: NextFunction,
): Promise<void> {
  if (!tokenProjectId) {
    sendError(
      res,
      503,
      'AUTH_UNAVAILABLE',
      'Konfigurasi verifikasi token Firebase tidak tersedia di server.',
    );
    return;
  }
  const authHeader = req.headers.authorization;
  if (!authHeader || typeof authHeader !== 'string' || !authHeader.startsWith('Bearer ')) {
    sendError(
      res,
      401,
      'UNAUTHORIZED',
      'Token autentikasi Firebase diperlukan untuk mengakses endpoint ini.',
    );
    return;
  }
  const token = authHeader.slice('Bearer '.length).trim();
  if (!token || token.length > 4096) {
    sendError(res, 401, 'UNAUTHORIZED', 'Format token autentikasi tidak valid.');
    return;
  }

  try {
    // Verified strictly via Google's official public X.509 certs (no Admin SDK, no IAM)
    const decoded = await verifyFirebaseIdToken(token, tokenProjectId);
    if (!decoded.uid) {
      sendError(res, 401, 'UNAUTHORIZED', 'Token autentikasi tidak memiliki uid yang sah.');
      return;
    }
    req.authUid = decoded.uid;
    req.idToken = token;
    if (!checkRateLimit(`uid:${decoded.uid}`, res)) return;
    next();
  } catch {
    sendError(
      res,
      401,
      'INVALID_TOKEN',
      'Token autentikasi Firebase tidak valid atau sudah kedaluwarsa. Silakan masuk ulang.',
    );
  }
}

const app = express();
app.disable('x-powered-by');
app.set('trust proxy', 1);

// Security headers (no X-Frame-Options so iframe preview works)
app.use((_req, res, next) => {
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Referrer-Policy', 'same-origin');
  next();
});

// Strict same-origin CORS + no-store
app.use('/api', (req: Request, res: Response, next: NextFunction) => {
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('Vary', 'Origin');

  if (!isSameOrigin(req)) {
    sendError(
      res,
      403,
      'CORS_FORBIDDEN',
      'Permintaan lintas-origin tidak diizinkan pada backend RusaAi.',
    );
    return;
  }

  const origin = req.headers.origin;
  if (origin) {
    res.setHeader('Access-Control-Allow-Origin', origin);
    res.setHeader('Access-Control-Allow-Methods', 'GET,POST,PATCH,DELETE,OPTIONS');
    res.setHeader(
      'Access-Control-Allow-Headers',
      'Content-Type, Authorization, Idempotency-Key',
    );
  }

  if (req.method === 'OPTIONS') {
    res.status(204).end();
    return;
  }

  next();
});

// Strict JSON body size limit
app.use('/api', express.json({limit: '64kb', strict: true}));

// Consistent JSON error for malformed JSON or oversized body
app.use(
  '/api',
  (err: unknown, _req: Request, res: Response, next: NextFunction) => {
    if (err instanceof SyntaxError && 'status' in err) {
      sendError(
        res,
        400,
        'INVALID_JSON',
        'Format JSON tidak valid atau tidak dapat dibaca.',
      );
      return;
    }
    if (
      typeof err === 'object' &&
      err !== null &&
      'type' in err &&
      (err as {type?: string}).type === 'entity.too.large'
    ) {
      sendError(
        res,
        413,
        'PAYLOAD_TOO_LARGE',
        'Ukuran body permintaan melebihi batas maksimum 64 KB.',
      );
      return;
    }
    next(err);
  },
);

// Klien MCP BI/Marketing online (server-side saja).
// Env: RUSA_BI_MCP_URL (mis. https://rusaai-bi-dd7c4.containers.snapdeploy.app/mcp)
// dan RUSA_BI_MCP_TOKEN (token mentah, hanya di env server, tidak pernah
// dikirim ke browser/log/repo). Env kosong = jujur NOT VERIFIED.
const BI_MCP_PROTOCOL = '2026-07-28';
type BiMcpProbe = {
  configured: boolean;
  connected: boolean;
  toolCount: number;
  toolNames: string[];
  detail: string;
};
let biMcpCache: {at: number; probe: BiMcpProbe} | null = null;

async function biMcpRpc(
  method: string,
  params: Record<string, unknown>,
  toolName?: string,
): Promise<unknown> {
  const url = (process.env.RUSA_BI_MCP_URL || '').trim();
  const token = (process.env.RUSA_BI_MCP_TOKEN || '').trim();
  if (!url || !token) throw new Error('RUSA_BI_MCP_URL/RUSA_BI_MCP_TOKEN kosong');
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${token}`,
    'MCP-Protocol-Version': BI_MCP_PROTOCOL,
    'Mcp-Method': method,
  };
  if (toolName) headers['Mcp-Name'] = toolName;
  const resp = await fetch(url, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      jsonrpc: '2.0',
      id: 1,
      method,
      params: {
        ...params,
        _meta: {
          'io.modelcontextprotocol/protocolVersion': BI_MCP_PROTOCOL,
          'io.modelcontextprotocol/clientCapabilities': {},
          'io.modelcontextprotocol/clientInfo': {name: 'rusaai-live', version: '1.0.0'},
        },
      },
    }),
    signal: AbortSignal.timeout(20000),
  });
  const data = (await resp.json().catch(() => null)) as {
    result?: unknown;
    error?: {message?: string};
  } | null;
  if (!resp.ok || !data || data.error) {
    throw new Error(
      `MCP HTTP ${resp.status}${data?.error?.message ? `: ${data.error.message}` : ''}`,
    );
  }
  return data.result;
}

async function probeBiMcp(): Promise<BiMcpProbe> {
  const configured = Boolean(
    (process.env.RUSA_BI_MCP_URL || '').trim() &&
      (process.env.RUSA_BI_MCP_TOKEN || '').trim(),
  );
  if (!configured) {
    return {
      configured: false,
      connected: false,
      toolCount: 0,
      toolNames: [],
      detail: 'Env RUSA_BI_MCP_URL/RUSA_BI_MCP_TOKEN belum dipasang di server app.',
    };
  }
  if (biMcpCache && Date.now() - biMcpCache.at < 60000) return biMcpCache.probe;
  let probe: BiMcpProbe;
  try {
    const result = (await biMcpRpc('tools/list', {})) as {
      tools?: Array<{name?: string}>;
    };
    const toolNames = (result.tools || [])
      .map((t) => String(t.name || ''))
      .filter(Boolean);
    probe = {
      configured: true,
      connected: toolNames.length > 0,
      toolCount: toolNames.length,
      toolNames,
      detail: `Terhubung ke MCP BI/Marketing online; tools/list terautentikasi mengembalikan ${toolNames.length} tool.`,
    };
  } catch (err) {
    probe = {
      configured: true,
      connected: false,
      toolCount: 0,
      toolNames: [],
      detail: `Gagal menghubungi MCP BI/Marketing online: ${err instanceof Error ? err.message : 'error tidak dikenal'}`,
    };
  }
  biMcpCache = {at: Date.now(), probe};
  return probe;
}

async function getMcpStatusPayload() {
  const bi = await probeBiMcp();
  return {
    verified: bi.connected,
    note: HONEST_LABELS.mcpExplain,
    plugins: [
      {
        id: 'mcp-bi-marketing',
        name: 'RusaAi BI/Marketing MCP',
        verificationStatus: bi.connected ? ('SIAP' as const) : ('NOT VERIFIED' as const),
        connected: bi.connected,
        toolCount: bi.toolCount,
        toolNames: bi.toolNames,
        detail: bi.detail,
      },
      {
        id: 'mcp-verity',
        name: 'Verity MCP',
        verificationStatus: 'NOT VERIFIED' as const,
        connected: false,
        detail: HONEST_LABELS.mcpRemote,
      },
      {
        id: 'mcp-zero-cost',
        name: 'Zero-Cost Studio MCP',
        verificationStatus: 'NOT VERIFIED' as const,
        connected: false,
        detail: HONEST_LABELS.mcpRemote,
      },
    ],
  };
}

function getModeFlowStatusPayload() {
  return {
    name: 'Mode Flow',
    verificationStatus: 'NOT VERIFIED' as const,
    connected: false,
    detail: HONEST_LABELS.modeFlow,
  };
}


// Halaman kepercayaan publik (transparansi otomasi sah)
for (const [route, title, body] of [
  ['/bot-info', 'RusaAi — Info Otomasi', 'RusaAi adalah chat orchestrator berbantuan AI. Aksi eksternal nonaktif secara default; hasil berupa draf untuk ditinjau manusia. RusaAi tidak menyamar sebagai manusia dan tidak mengakali CAPTCHA atau batas platform.'],
  ['/privacy', 'RusaAi — Privasi', 'Data tugas/chat tersimpan per akun pengguna di Cloud Firestore dengan aturan akses per pemilik. Token tidak dicatat di log.'],
  ['/terms', 'RusaAi — Ketentuan', 'Penggunaan wajib mematuhi ketentuan platform tujuan. Persetujuan pengguna tidak membatalkan larangan platform.'],
] as const) {
  app.get(route, (_req: Request, res: Response) => {
    res.type('html').send(`<!doctype html><html lang="id"><head><meta charset="utf-8"><title>${title}</title></head><body><h1>${title}</h1><p>${body}</p></body></html>`);
  });
}

// Gerbang Authenticator 1 pengguna (TOTP mandiri, tidak terkait Google).
// Secret hanya dari env server; env tidak lengkap = fail-closed:
// login 503, sesi tidak pernah sah, endpoint terlindungi tetap 401.
const totpGate = createTotpGate(configFromEnv(process.env));
if (!totpGate.configured) {
  console.warn(
    'PERINGATAN: gerbang Authenticator belum dikonfigurasi ' +
      '(RUSAAI_TOTP_SECRET_BASE32/RUSAAI_SESSION_SECRET kosong) — login Authenticator nonaktif (503).',
  );
}

app.get('/login', (_req: Request, res: Response) => {
  res.setHeader('Cache-Control', 'no-store');
  if (!totpGate.configured) {
    res
      .status(503)
      .type('html')
      .send(
        '<!doctype html><html lang="id"><head><meta charset="utf-8">' +
          '<meta name="viewport" content="width=device-width, initial-scale=1">' +
          '<title>RusaAi — Masuk</title></head><body>' +
          '<h1>Login Authenticator belum dikonfigurasi</h1>' +
          '<p>Environment gerbang belum dipasang di server. Hubungi pemilik RusaAi.</p>' +
          '</body></html>',
      );
    return;
  }
  res.type('html').send(GATE_PAGE_HTML);
});
app.post('/api/auth/totp/login', (req: Request, res: Response) => {
  totpGate.loginHandler(req, res);
});
app.post('/api/auth/totp/logout', (req: Request, res: Response) => {
  totpGate.logoutHandler(req, res);
});
app.get('/api/auth/totp/session', (req: Request, res: Response) => {
  totpGate.sessionHandler(req, res);
});

// Public route: GET /api/health (IP rate-limited, reveals zero user data)
app.get('/api/health', async (req: Request, res: Response) => {
  if (!checkRateLimit(`ip:${getClientIp(req)}`, res)) return;
  const biMcp = await probeBiMcp();

  res.json({
    ok: true,
    checkedAt: new Date().toISOString(),
    backend: {
      status: 'SIAP',
      label:
        store.mode === 'firestore-rest'
          ? 'Backend SIAP (Firestore REST)'
          : 'Backend SIAP (pratinjau)',
      storageMode: store.mode,
      storageLabel: store.label,
      tokenVerificationEnabled: Boolean(tokenProjectId),
      totpGateConfigured: totpGate.configured,
      tokenVerifierMode: 'jose-rs256-firebase-securetoken-x509',
      firestoreConfigured: Boolean(
        firebaseMeta.projectId && firebaseMeta.firestoreDatabaseId,
      ),
      firestoreRegion: 'us-east1',
      firestoreAuthMode:
        store.mode === 'firestore-rest' ? 'user-id-token-rest' : 'memory',
      adminSdkInstalled: false,
      adminSdkForFirestore: false,
      serverDirectFirestore: store.mode === 'firestore-rest',
      auditTrustNote:
        'Koleksi audit adalah catatan aktivitas append-only yang dapat ditulis pemilik terautentikasi (bukan trusted security audit).',
      firestoreNote:
        'Bebas Admin SDK sepenuhnya (kompatibel AI Studio Starter Tier). Verifikasi JWT RS256 memakai jose terhadap sertifikat publik Firebase Secure Token (alg, kid, iss, aud, exp, iat, auth_time, sub, sign_in_provider google.com, email_verified true, skew maks 60 detik), lalu Firestore REST API memakai ID token pengguna.',
    },
    components: [
      {
        name:
          store.mode === 'firestore-rest'
            ? 'Backend RusaAi (Firestore REST)'
            : 'Backend RusaAi (pratinjau)',
        status: 'SIAP',
        detail: store.label,
      },
      {
        name: 'Verifikasi Token Firebase (server)',
        status: tokenProjectId ? 'SIAP' : 'NOT VERIFIED',
        detail: tokenProjectId
          ? 'jose RS256 via sertifikat Firebase Secure Token (iss/aud/exp/iat/auth_time/sub/google.com/email_verified, skew 60s, fail-closed).'
          : 'Konfigurasi projectId Firebase tidak ditemukan.',
      },
      {
        name: 'Cloud Firestore (us-east1)',
        status: 'NOT VERIFIED',
        detail:
          store.mode === 'firestore-rest'
            ? 'Menggunakan Firestore REST API + ID token pengguna di bawah firestore.rules (tanpa Admin SDK Firestore). Permanen diverifikasi setelah login Google dan probe tulis-baca cocok.'
            : 'Konfigurasi Firestore tidak lengkap; memakai memori sementara.',
      },
      {
        name: 'Routing & Policy deterministik',
        status: 'SIAP',
        detail: 'T0–T4 dan evaluasi policy fail-closed aktif di server.',
      },
      {
        name: 'RusaAi BI/Marketing MCP',
        status: biMcp.connected ? 'SIAP' : 'NOT VERIFIED',
        detail: biMcp.detail,
        toolCount: biMcp.toolCount,
      },
      {
        name: 'Verity MCP',
        status: 'NOT VERIFIED',
        detail: HONEST_LABELS.mcpRemote,
      },
      {
        name: 'Zero-Cost Studio MCP',
        status: 'NOT VERIFIED',
        detail: HONEST_LABELS.mcpRemote,
      },
      {
        name: 'Mode Flow',
        status: 'NOT VERIFIED',
        detail: HONEST_LABELS.modeFlow,
      },
      {
        name: 'Reasoning model besar',
        status: 'BLOCKED',
        detail: HONEST_LABELS.bigModel,
      },
    ],
  });
});

// Rute di bawah: endpoint data Firestore (tasks/workers) tetap wajib token
// Firebase terverifikasi (uid strictly from token). Endpoint backend
// non-Firestore menerima sesi Authenticator (TOTP) ATAU token Firebase;
// jalur Firebase tidak diturunkan keamanannya.
const TOTP_OR_FIREBASE_PATHS: ReadonlySet<string> = new Set([
  '/external/action',
  '/routing/decide',
  '/policy/evaluate',
  '/mcp/status',
  '/mcp/bi/call',
  '/mode-flow/status',
  '/reasoning',
]);

app.use('/api', (req: AuthedRequest, res: Response, next: NextFunction) => {
  const subPath = req.path.replace(/^\/api/, '');
  if (
    TOTP_OR_FIREBASE_PATHS.has(subPath) &&
    totpGate.verifySessionCookie(req.headers.cookie)
  ) {
    req.authUid = 'owner';
    if (!checkRateLimit('totp:owner', res)) return;
    next();
    return;
  }
  void requireFirebaseAuth(req, res, next);
});


// POST /api/external/action — gerbang Action Broker (default OFF, kill switch)
app.post('/api/external/action', (req: AuthedRequest, res: Response) => {
  const verdict = evaluateExternalAction({
    url: String(req.body?.url || ''),
    method: String(req.body?.method || 'POST'),
    payload: req.body?.payload,
    approvalHash: req.body?.approvalHash,
    idempotencyKey: req.body?.idempotencyKey,
  });
  res.status(verdict.status).json({ok: verdict.allowed, code: verdict.code, message: verdict.message});
});

// GET /api/workers
app.get(
  '/api/workers',
  asyncRoute(async (req: AuthedRequest, res: Response) => {
    const ownerUid = req.authUid!;
    const idToken = req.idToken!;
    const limit = parsePageLimit(req.query.limit);
    const workers = await store.listWorkers(ownerUid, limit, idToken);
    const activeCount = workers.filter((w) => w.status === 'berjalan').length;
    res.json({
      ok: true,
      storageMode: store.mode,
      storageLabel: store.label,
      maxActive: MAX_ACTIVE_WORKERS,
      activeCount,
      limit,
      workers,
    });
  }),
);

// GET /api/tasks (pagination max 50, scoped by ownerUid, excludes soft-deleted)
app.get(
  '/api/tasks',
  asyncRoute(async (req: AuthedRequest, res: Response) => {
    const ownerUid = req.authUid!;
    const idToken = req.idToken!;
    const limit = parsePageLimit(req.query.limit);
    const {tasks, hasMore} = await store.listTasks(ownerUid, limit, idToken);
    res.json({
      ok: true,
      storageMode: store.mode,
      storageLabel: store.label,
      limit,
      hasMore,
      tasks,
    });
  }),
);

// POST /api/tasks (REQUIRES Idempotency-Key header; 409 on mismatched payload)
app.post(
  '/api/tasks',
  asyncRoute(async (req: AuthedRequest, res: Response) => {
  const ownerUid = req.authUid!;
  const idToken = req.idToken!;
  if (!isPlainObject(req.body)) {
    sendError(res, 400, 'INVALID_BODY', 'Body permintaan harus berupa objek JSON.');
    return;
  }

  // Strictly reject client attempts to supply ownerUid/ownerId in body
  if ('ownerUid' in req.body || 'ownerId' in req.body) {
    sendError(
      res,
      400,
      'OWNER_FIELD_FORBIDDEN',
      'Field kepemilikan tidak boleh dikirim dari client; server mengambil uid dari token.',
    );
    return;
  }

  const rawIdemKey = req.headers['idempotency-key'];
  const idempotencyKey =
    typeof rawIdemKey === 'string' ? rawIdemKey.trim() : '';
  if (!idempotencyKey || !SAFE_IDEM_KEY_REGEX.test(idempotencyKey)) {
    sendError(
      res,
      400,
      'IDEMPOTENCY_KEY_REQUIRED',
      'Header Idempotency-Key wajib diisi (1–128 karakter alfanumerik, _, -, :, .).',
    );
    return;
  }

  const title = sanitizeString(req.body.title, MAX_TITLE_LEN);
  if (!title) {
    sendError(
      res,
      400,
      'INVALID_TITLE',
      `Judul tugas wajib diisi (maksimum ${MAX_TITLE_LEN} karakter).`,
    );
    return;
  }

  const workers = await store.listWorkers(ownerUid, MAX_PAGE_SIZE, idToken);
  const requestedWorkerId =
    req.body.workerId !== undefined
      ? sanitizeString(req.body.workerId, 128)
      : null;
  const requestedWorkerName =
    req.body.workerName !== undefined
      ? sanitizeString(req.body.workerName, 80)
      : null;

  if (req.body.workerId !== undefined && !requestedWorkerId) {
    sendError(res, 400, 'INVALID_WORKER', 'workerId tidak valid.');
    return;
  }
  if (req.body.workerName !== undefined && !requestedWorkerName) {
    sendError(res, 400, 'INVALID_WORKER', 'workerName tidak valid.');
    return;
  }

  const matchedWorker =
    (requestedWorkerId
      ? workers.find((w) => w.id === requestedWorkerId)
      : undefined) ||
    (requestedWorkerName
      ? workers.find(
          (w) =>
            w.name.toLowerCase() === requestedWorkerName.toLowerCase() ||
            w.name.toLowerCase().includes(requestedWorkerName.toLowerCase()),
        )
      : undefined) ||
    workers[0];

  if (!matchedWorker) {
    sendError(res, 404, 'WORKER_NOT_FOUND', 'Worker penanggung tidak ditemukan.');
    return;
  }

  const explicitProd =
    typeof req.body.isProductionHandoff === 'boolean'
      ? req.body.isProductionHandoff
      : isProductionTask(title, matchedWorker.name);

  const customResult =
    req.body.result !== undefined
      ? sanitizeString(req.body.result, MAX_TEXT_LEN)
      : undefined;
  if (req.body.result !== undefined && customResult === null) {
    sendError(
      res,
      400,
      'INVALID_RESULT',
      `Field hasil melebihi batas ${MAX_TEXT_LEN} karakter atau bukan teks.`,
    );
    return;
  }

  const payloadHash = hashPayload({
    title,
    workerId: matchedWorker.id,
    workerName: matchedWorker.name,
    isProductionHandoff: explicitProd,
    result: customResult || '',
  });

  const routing = routeTask(title);
  const activeCount = workers.filter((w) => w.status === 'berjalan').length;

  const isDenied = routing.decision === 'DENY';
  const canRunNow =
    !isDenied &&
    (matchedWorker.status === 'berjalan' || activeCount < MAX_ACTIVE_WORKERS);
  const initialStatus: TaskStatus = isDenied
    ? 'cancelled'
    : canRunNow
      ? 'running'
      : 'queued';
  const initReason = isDenied
    ? `Ditolak policy (${routing.reasonCode}): ${routing.reason}`
    : canRunNow
      ? `Ditugaskan ke ${matchedWorker.name} (${routing.tier} ALLOW).`
      : `WIP maksimum ${MAX_ACTIVE_WORKERS} worker aktif tercapai; masuk antrean queued.`;

  const created = await store.createTaskIdempotent(
    {
      ownerUid,
      idempotencyKey,
      title,
      workerId: matchedWorker.id,
      workerName: matchedWorker.name,
      status: initialStatus,
      reason: initReason,
      result: customResult || undefined,
      tier: routing.tier,
      decision: routing.decision,
      isProductionHandoff: explicitProd,
      qcStatus: isDenied
        ? explicitProd
          ? 'ditolak'
          : 'belum-perlu'
        : explicitProd
          ? 'menunggu-qc'
          : 'belum-perlu',
    },
    payloadHash,
    idToken,
  );

  if (!created.ok) {
    sendError(
      res,
      409,
      'IDEMPOTENCY_CONFLICT',
      'Idempotency-Key yang sama sudah dipakai dengan isi tugas berbeda.',
    );
    return;
  }

  if (!created.replayed && canRunNow) {
    await store.updateWorkerStatus(
      ownerUid,
      matchedWorker.id,
      'berjalan',
      `Mengerjakan tugas: ${title.slice(0, 60)}`,
      idToken,
    );
  }

  res.status(created.replayed ? 200 : 201).json({
    ok: true,
    idempotentReplay: created.replayed,
    storageMode: store.mode,
    storageLabel: store.label,
    routing,
    task: created.task,
  });
}),
);

// PATCH /api/tasks/:id (strict V6 state transitions + ownerUid check)
app.patch(
  '/api/tasks/:id',
  asyncRoute(async (req: AuthedRequest, res: Response) => {
  const ownerUid = req.authUid!;
  const idToken = req.idToken!;
  const id = req.params.id;
  if (!id || !SAFE_ID_REGEX.test(id)) {
    sendError(res, 400, 'INVALID_ID', 'ID tugas tidak valid.');
    return;
  }
  if (!isPlainObject(req.body)) {
    sendError(res, 400, 'INVALID_BODY', 'Body permintaan harus berupa objek JSON.');
    return;
  }

  const existing = await store.getTaskById(ownerUid, id, idToken);
  if (!existing) {
    sendError(res, 404, 'TASK_NOT_FOUND', 'Tugas tidak ditemukan.');
    return;
  }

  const patch: Parameters<typeof store.updateTask>[2] = {};

  if (req.body.title !== undefined) {
    const cleanTitle = sanitizeString(req.body.title, MAX_TITLE_LEN);
    if (!cleanTitle) {
      sendError(
        res,
        400,
        'INVALID_TITLE',
        `Judul tugas wajib diisi (maksimum ${MAX_TITLE_LEN} karakter).`,
      );
      return;
    }
    patch.title = cleanTitle;
  }

  if (req.body.status !== undefined) {
    if (
      typeof req.body.status !== 'string' ||
      !ALLOWED_TASK_STATUSES.has(req.body.status as TaskStatus)
    ) {
      sendError(
        res,
        400,
        'INVALID_STATUS',
        `Status harus salah satu dari: ${VALID_TASK_STATUSES.join(', ')}.`,
      );
      return;
    }
    const nextStatus = req.body.status as TaskStatus;
    if (!canTransitionTaskStatus(existing.status, nextStatus)) {
      const allowed = getAllowedNextStatuses(existing.status);
      sendError(
        res,
        409,
        'INVALID_STATUS_TRANSITION',
        isTerminalTaskStatus(existing.status)
          ? `Status ${existing.status} bersifat final dan tidak dapat diubah.`
          : `Transisi ${existing.status} → ${nextStatus} tidak diizinkan. Yang sah: ${allowed.join(', ')}.`,
      );
      return;
    }
    if (nextStatus === 'running' && existing.status !== 'running') {
      const workers = await store.listWorkers(ownerUid, MAX_PAGE_SIZE, idToken);
      const running = workers.filter((w) => w.status === 'berjalan');
      const alreadyRunning = running.some((w) => w.id === existing.workerId);
      if (!alreadyRunning && running.length >= MAX_ACTIVE_WORKERS) {
        sendError(
          res,
          409,
          'WIP_LIMIT_REACHED',
          `Ditolak: WIP maksimum ${MAX_ACTIVE_WORKERS} worker aktif tercapai.`,
        );
        return;
      }
    }
    patch.status = nextStatus;
  }

  if (req.body.reason !== undefined) {
    const cleanReason = sanitizeString(req.body.reason, MAX_REASON_LEN);
    if (cleanReason === null) {
      sendError(
        res,
        400,
        'INVALID_REASON',
        `Alasan maksimal ${MAX_REASON_LEN} karakter.`,
      );
      return;
    }
    patch.reason = cleanReason || existing.reason;
  }

  if (req.body.result !== undefined) {
    const cleanResult = sanitizeString(req.body.result, MAX_TEXT_LEN);
    if (cleanResult === null) {
      sendError(
        res,
        400,
        'INVALID_RESULT',
        `Hasil maksimal ${MAX_TEXT_LEN} karakter.`,
      );
      return;
    }
    patch.result = cleanResult;
  }

  if (req.body.qcStatus !== undefined) {
    if (
      typeof req.body.qcStatus !== 'string' ||
      !ALLOWED_QC_STATUSES.has(
        req.body.qcStatus as 'belum-perlu' | 'menunggu-qc' | 'lolos' | 'ditolak',
      )
    ) {
      sendError(res, 400, 'INVALID_QC_STATUS', 'Status QC tidak valid.');
      return;
    }
    const qcStatus = req.body.qcStatus as
      | 'belum-perlu'
      | 'menunggu-qc'
      | 'lolos'
      | 'ditolak';

    if (qcStatus === 'lolos' || qcStatus === 'ditolak') {
      const qcWorkerId = sanitizeString(req.body.qcWorkerId, 128);
      const qcEvidence = sanitizeString(req.body.qcEvidence, MAX_REASON_LEN);
      if (!qcWorkerId) {
        sendError(
          res,
          400,
          'QC_WORKER_REQUIRED',
          'Worker QC terpisah wajib dipilih.',
        );
        return;
      }
      if (qcWorkerId === existing.workerId) {
        sendError(
          res,
          400,
          'QC_SELF_APPROVAL_DENIED',
          'Produsen tidak boleh meloloskan atau menolak hasil sendiri.',
        );
        return;
      }
      const reviewer = await store.getWorkerById(ownerUid, qcWorkerId, idToken);
      if (!reviewer) {
        sendError(res, 404, 'QC_WORKER_NOT_FOUND', 'Worker QC tidak ditemukan.');
        return;
      }
      if (qcStatus === 'lolos' && !qcEvidence) {
        sendError(
          res,
          400,
          'QC_EVIDENCE_REQUIRED',
          'Handoff produksi wajib menyertakan bukti QC sebelum lolos.',
        );
        return;
      }
      patch.qcWorkerId = reviewer.id;
      patch.qcWorkerName = reviewer.name;
      patch.qcEvidence = qcEvidence || '';
      patch.qcNote =
        qcStatus === 'lolos'
          ? `QC lolos oleh ${reviewer.name}. Bukti: ${qcEvidence}`
          : `QC ditolak oleh ${reviewer.name}. Catatan: ${qcEvidence || 'Perlu revisi.'}`;
      patch.reason = patch.qcNote;
    }
    patch.qcStatus = qcStatus;
  }

  const updated = await store.updateTask(ownerUid, id, patch, idToken);
  if (!updated) {
    sendError(res, 404, 'TASK_NOT_FOUND', 'Tugas tidak ditemukan.');
    return;
  }

  if (patch.status) {
    const workerStatus =
      patch.status === 'running'
        ? 'berjalan'
        : patch.status === 'waiting'
          ? 'menunggu'
          : patch.status === 'failed' || patch.status === 'cancelled'
            ? 'terblokir'
            : patch.status === 'completed'
              ? 'selesai'
              : 'siap';
    await store.updateWorkerStatus(
      ownerUid,
      updated.workerId,
      workerStatus,
      patch.reason || `Status tugas: ${patch.status}`,
      idToken,
    );
  }

  res.json({
    ok: true,
    storageMode: store.mode,
    storageLabel: store.label,
    task: updated,
  });
}),
);

// DELETE /api/tasks/:id (SOFT-DELETE only)
app.delete(
  '/api/tasks/:id',
  asyncRoute(async (req: AuthedRequest, res: Response) => {
  const ownerUid = req.authUid!;
  const idToken = req.idToken!;
  const id = req.params.id;
  if (!id || !SAFE_ID_REGEX.test(id)) {
    sendError(res, 400, 'INVALID_ID', 'ID tugas tidak valid.');
    return;
  }
  const deleted = await store.softDeleteTask(ownerUid, id, idToken);
  if (!deleted) {
    sendError(res, 404, 'TASK_NOT_FOUND', 'Tugas tidak ditemukan atau sudah dihapus.');
    return;
  }
  res.json({
    ok: true,
    softDeleted: true,
    storageMode: store.mode,
    storageLabel: store.label,
    deletedId: id,
    deletedAt: deleted.deletedAt,
  });
}),
);

// POST /api/routing/decide
app.post('/api/routing/decide', (req: Request, res: Response) => {
  if (!isPlainObject(req.body)) {
    sendError(res, 400, 'INVALID_BODY', 'Body permintaan harus berupa objek JSON.');
    return;
  }
  const rawInput = req.body.input ?? req.body.task;
  const input = sanitizeString(rawInput, MAX_TEXT_LEN);
  if (!input) {
    sendError(
      res,
      400,
      'INVALID_INPUT',
      `Deskripsi tugas wajib diisi (maksimum ${MAX_TEXT_LEN} karakter).`,
    );
    return;
  }
  const tool =
    req.body.tool !== undefined ? sanitizeString(req.body.tool, MAX_TOOL_LEN) : '';
  if (tool === null) {
    sendError(
      res,
      400,
      'INVALID_TOOL',
      `Nama tool tidak valid (maksimum ${MAX_TOOL_LEN} karakter).`,
    );
    return;
  }

  const routing = routeTask(input, tool);
  res.json({
    ok: true,
    source: 'backend-deterministik',
    routing,
  });
});

// POST /api/policy/evaluate
app.post('/api/policy/evaluate', (req: Request, res: Response) => {
  if (!isPlainObject(req.body)) {
    sendError(res, 400, 'INVALID_BODY', 'Body permintaan harus berupa objek JSON.');
    return;
  }
  const rawAction = req.body.action ?? req.body.input ?? '';
  const action =
    typeof rawAction === 'string' && rawAction.length <= MAX_TEXT_LEN
      ? rawAction
      : null;
  if (action === null) {
    sendError(
      res,
      400,
      'INVALID_ACTION',
      `Aksi harus berupa teks (maksimum ${MAX_TEXT_LEN} karakter).`,
    );
    return;
  }
  const tool =
    req.body.tool !== undefined ? sanitizeString(req.body.tool, MAX_TOOL_LEN) : '';
  if (tool === null) {
    sendError(
      res,
      400,
      'INVALID_TOOL',
      `Nama tool tidak valid (maksimum ${MAX_TOOL_LEN} karakter).`,
    );
    return;
  }

  const policy = evaluatePolicy(action, tool);
  res.json({
    ok: true,
    source: 'backend-deterministik',
    policy,
  });
});

// GET /api/mcp/status
app.get('/api/mcp/status', async (_req: Request, res: Response) => {
  res.json({
    ok: true,
    ...(await getMcpStatusPayload()),
  });
});

// POST /api/mcp/bi/call — panggil tool MCP BI/Marketing dari server app.
// Wajib sesi Authenticator/token Firebase (gerbang di atas). Hasil tool
// diteruskan apa adanya, termasuk approval_required; endpoint ini tidak
// menjalankan aksi eksternal/akun apa pun di luar MCP analisis tersebut.
app.post('/api/mcp/bi/call', async (req: AuthedRequest, res: Response) => {
  const name = typeof req.body?.name === 'string' ? req.body.name.trim() : '';
  const args =
    req.body?.arguments && typeof req.body.arguments === 'object'
      ? (req.body.arguments as Record<string, unknown>)
      : {};
  if (!name) {
    sendError(res, 400, 'INVALID_BODY', 'Field name (nama tool MCP) wajib diisi.');
    return;
  }
  const probe = await probeBiMcp();
  if (!probe.configured) {
    sendError(res, 503, 'MCP_NOT_VERIFIED', probe.detail);
    return;
  }
  if (!probe.toolNames.includes(name)) {
    sendError(res, 400, 'UNKNOWN_TOOL', `Tool MCP tidak dikenal: ${name}`);
    return;
  }
  try {
    const result = await biMcpRpc('tools/call', {name, arguments: args}, name);
    res.json({ok: true, tool: name, result});
  } catch (err) {
    sendError(
      res,
      502,
      'MCP_CALL_FAILED',
      err instanceof Error ? err.message : 'Panggilan MCP gagal.',
    );
  }
});

// GET /api/mode-flow/status
app.get('/api/mode-flow/status', (_req: Request, res: Response) => {
  res.json({
    ok: true,
    ...getModeFlowStatusPayload(),
  });
});

// POST /api/reasoning (honest server-side proxy stub — never calls external APIs)
app.post('/api/reasoning', (req: Request, res: Response) => {
  if (!isPlainObject(req.body)) {
    sendError(res, 400, 'INVALID_BODY', 'Body permintaan harus berupa objek JSON.');
    return;
  }
  const prompt =
    req.body.prompt !== undefined
      ? sanitizeString(req.body.prompt, MAX_TEXT_LEN)
      : '';
  if (prompt === null) {
    sendError(
      res,
      400,
      'INVALID_PROMPT',
      `Prompt harus berupa teks (maksimum ${MAX_TEXT_LEN} karakter).`,
    );
    return;
  }

  res.json({
    ok: false,
    blocked: true,
    status: 'BLOCKED',
    reasonCode: HONEST_LABELS.bigModel,
    message:
      'BLOCKED_NEEDS_BIG_MODEL — Backend pratinjau tidak memiliki API key model besar dan tidak memanggil layanan eksternal apa pun.',
  });
});

// Catch-all for unknown /api/* routes with consistent JSON error
app.all('/api/*', (_req: Request, res: Response) => {
  sendError(res, 404, 'NOT_FOUND', 'Endpoint API tidak ditemukan.');
});

// Generic safe error handler
app.use((_err: unknown, req: Request, res: Response, _next: NextFunction) => {
  if (req.path.startsWith('/api')) {
    sendError(
      res,
      500,
      'INTERNAL_ERROR',
      'Terjadi kesalahan internal pada backend pratinjau.',
    );
    return;
  }
  res.status(500).send('Terjadi kesalahan server.');
});

async function startServer() {
  if (!isProduction) {
    const {createServer: createViteServer} = await import('vite');
    const vite = await createViteServer({
      server: {middlewareMode: true},
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distDir = path.resolve(__dirname, 'dist');
    if (fs.existsSync(distDir)) {
      app.use(express.static(distDir));
      app.get('*', (_req, res) => {
        res.sendFile(path.join(distDir, 'index.html'));
      });
    }
  }

  app.listen(PORT, '0.0.0.0', () => {
    console.log(`RusaAi server listening on http://0.0.0.0:${PORT}`);
  });
}

export default app;

if (!process.env.VERCEL) {
  startServer().catch((err) => {
  console.error(
    'Failed to start RusaAi server:',
    err instanceof Error ? err.message : err,
  );
  process.exit(1);
});
}
