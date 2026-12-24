import crypto from 'node:crypto';
import type {
  PolicyDecision,
  RouteTier,
  TaskStatus,
  Worker,
  WorkerStatus,
} from '../src/types/rusa.ts';
import type {
  CreateTaskInput,
  CreateTaskResult,
  ServerTask,
  TaskStoreAdapter,
  UpdateTaskInput,
} from './storage.ts';
import {MAX_PAGE_SIZE} from './storage.ts';

export const FIRESTORE_REST_STORAGE_LABEL =
  'Cloud Firestore via REST API (ID token pengguna — kompatibel Starter Tier, tanpa Admin SDK Firestore)';

const REST_TIMEOUT_MS = 8_000;

export class FirestoreRestError extends Error {
  public readonly httpStatus: number;
  public readonly code: string;

  constructor(httpStatus: number, code: string, message: string) {
    super(message);
    this.name = 'FirestoreRestError';
    this.httpStatus = httpStatus;
    this.code = code;
  }
}

type FirestoreValue =
  | {stringValue: string}
  | {booleanValue: boolean}
  | {integerValue: string}
  | {timestampValue: string}
  | {nullValue: null};

interface FirestoreDoc {
  name: string;
  fields?: Record<string, FirestoreValue>;
  createTime?: string;
  updateTime?: string;
}

interface FirestoreRunQueryRow {
  document?: FirestoreDoc;
  readTime?: string;
}

interface FirestoreErrorPayload {
  error?: {
    code?: number;
    message?: string;
    status?: string;
  };
}

function getDocIdFromName(name: string): string {
  const parts = name.split('/');
  return parts[parts.length - 1] || '';
}

function readString(fields: Record<string, FirestoreValue>, key: string): string {
  const v = fields[key];
  return v && 'stringValue' in v ? v.stringValue : '';
}

function readOptionalString(
  fields: Record<string, FirestoreValue>,
  key: string,
): string | undefined {
  const v = fields[key];
  return v && 'stringValue' in v ? v.stringValue : undefined;
}

function readBool(fields: Record<string, FirestoreValue>, key: string): boolean {
  const v = fields[key];
  return v && 'booleanValue' in v ? v.booleanValue : false;
}

function readTimestamp(
  fields: Record<string, FirestoreValue>,
  key: string,
  fallback: string,
): string {
  const v = fields[key];
  if (v && 'timestampValue' in v && v.timestampValue) return v.timestampValue;
  return fallback;
}

function readOptionalTimestamp(
  fields: Record<string, FirestoreValue>,
  key: string,
): string | undefined {
  const v = fields[key];
  if (v && 'timestampValue' in v && v.timestampValue) return v.timestampValue;
  return undefined;
}

function strVal(value: string): FirestoreValue {
  return {stringValue: value};
}

function boolVal(value: boolean): FirestoreValue {
  return {booleanValue: value};
}

function mapRestStatus(httpStatus: number, grpcStatus?: string): FirestoreRestError {
  if (httpStatus === 401 || grpcStatus === 'UNAUTHENTICATED') {
    return new FirestoreRestError(
      401,
      'INVALID_TOKEN',
      'Token autentikasi Firebase ditolak Firestore atau sudah kedaluwarsa. Silakan masuk ulang.',
    );
  }
  if (httpStatus === 403 || grpcStatus === 'PERMISSION_DENIED') {
    return new FirestoreRestError(
      403,
      'PERMISSION_DENIED',
      'Akses ditolak oleh Firestore security rules (pastikan akun Google terverifikasi dan milik Anda sendiri).',
    );
  }
  if (httpStatus === 404 || grpcStatus === 'NOT_FOUND') {
    return new FirestoreRestError(
      404,
      'NOT_FOUND',
      'Dokumen tidak ditemukan di Cloud Firestore.',
    );
  }
  if (httpStatus === 409 || grpcStatus === 'ALREADY_EXISTS') {
    return new FirestoreRestError(
      409,
      'ALREADY_EXISTS',
      'Dokumen dengan ID yang sama sudah ada di Firestore.',
    );
  }
  if (httpStatus === 429 || grpcStatus === 'RESOURCE_EXHAUSTED') {
    return new FirestoreRestError(
      429,
      'QUOTA_EXCEEDED',
      'Kuota gratis Firestore tercapai sementara. Data lokal tetap aman.',
    );
  }
  if (grpcStatus === 'FAILED_PRECONDITION') {
    return new FirestoreRestError(
      409,
      'PRECONDITION_FAILED',
      'Kondisi dokumen berubah atau tidak memenuhi prasyarat.',
    );
  }
  return new FirestoreRestError(
    502,
    'FIRESTORE_REST_ERROR',
    'Gagal menghubungi Cloud Firestore REST API.',
  );
}

export function makeDeterministicTaskDocId(
  ownerUid: string,
  idempotencyKey: string,
): string {
  const digest = crypto
    .createHash('sha256')
    .update(`${ownerUid}:${idempotencyKey}`)
    .digest('hex')
    .slice(0, 24);
  return `t-${digest}`;
}

function makeDeterministicWorkerDocId(ownerUid: string, rawId: string): string {
  const prefix = ownerUid.slice(0, 8);
  const safe = rawId.replace(/[^a-zA-Z0-9_-]/g, '-').slice(0, 80);
  return `mw-${prefix}-${safe || 'worker'}`;
}

function buildBaselineWorkers(ownerUid: string): Array<Worker & {docId: string}> {
  const now = new Date().toISOString();
  const base: Worker[] = [
    {
      id: 'worker-produksi',
      name: 'Produksi',
      role: 'Worker Produksi',
      charter:
        'Menjalankan eksekusi tugas lokal terstruktur dan menyiapkan paket handoff untuk ditinjau QC terpisah.',
      status: 'siap',
      statusReason: 'Menunggu perintah dari orchestrator (0 tugas berjalan).',
      createdAt: now,
    },
    {
      id: 'worker-qc',
      name: 'QC Independen',
      role: 'Quality Control',
      charter:
        'Memeriksa handoff produksi secara independen dan memverifikasi bukti sebelum meloloskan hasil.',
      status: 'siap',
      statusReason: 'Siap memeriksa handoff dari worker lain.',
      createdAt: now,
    },
    {
      id: 'worker-riset',
      name: 'Riset Lokal',
      role: 'Analisis & Dokumentasi',
      charter:
        'Menyusun ringkasan arsitektur, aturan routing, dan catatan sumber proyek secara baca-saja.',
      status: 'menunggu',
      statusReason: 'Menunggu konteks atau sumber proyek tambahan.',
      createdAt: now,
    },
  ];
  return base.map((w) => ({
    ...w,
    docId: makeDeterministicWorkerDocId(ownerUid, w.id),
  }));
}

function docToWorker(doc: FirestoreDoc): Worker {
  const f = doc.fields || {};
  const fallbackIso = doc.createTime || new Date().toISOString();
  const permission = readOptionalString(f, 'permission');
  return {
    id: getDocIdFromName(doc.name),
    name: readString(f, 'name'),
    role: readString(f, 'role'),
    charter: readString(f, 'charter'),
    status: (readString(f, 'status') as WorkerStatus) || 'siap',
    statusReason: readString(f, 'statusReason'),
    ...(readBool(f, 'isProjectAgent') ? {isProjectAgent: true} : {}),
    ...(readOptionalString(f, 'projectId')
      ? {projectId: readOptionalString(f, 'projectId')}
      : {}),
    ...(permission === 'Baca saja' || permission === 'Tulis lokal'
      ? {permission}
      : {}),
    createdAt: readTimestamp(f, 'createdAt', fallbackIso),
  };
}

function docToServerTask(doc: FirestoreDoc): ServerTask {
  const f = doc.fields || {};
  const fallbackIso = doc.updateTime || doc.createTime || new Date().toISOString();
  const createdAt = readTimestamp(f, 'createdAt', doc.createTime || fallbackIso);
  const updatedAt = readTimestamp(f, 'updatedAt', fallbackIso);
  const status = (readString(f, 'status') as TaskStatus) || 'queued';
  const reason = readString(f, 'reason');
  const result = readOptionalString(f, 'result');
  const deletedAt = readOptionalTimestamp(f, 'deletedAt');
  const qcWorkerId = readOptionalString(f, 'qcWorkerId');
  const qcWorkerName = readOptionalString(f, 'qcWorkerName');
  const qcEvidence = readOptionalString(f, 'qcEvidence');
  const qcNote = readOptionalString(f, 'qcNote');

  return {
    id: getDocIdFromName(doc.name),
    ownerUid: readString(f, 'ownerUid'),
    idempotencyKey: readString(f, 'idempotencyKey'),
    title: readString(f, 'title'),
    workerId: readString(f, 'workerId'),
    workerName: readString(f, 'workerName'),
    status,
    reason,
    ...(result !== undefined ? {result} : {}),
    tier: (readString(f, 'tier') as RouteTier) || 'T1',
    decision: (readString(f, 'decision') as PolicyDecision) || 'ALLOW',
    isProductionHandoff: readBool(f, 'isProductionHandoff'),
    qcStatus:
      (readString(f, 'qcStatus') as ServerTask['qcStatus']) || 'belum-perlu',
    ...(qcWorkerId ? {qcWorkerId} : {}),
    ...(qcWorkerName ? {qcWorkerName} : {}),
    ...(qcEvidence !== undefined ? {qcEvidence} : {}),
    ...(qcNote ? {qcNote} : {}),
    ...(deletedAt ? {deletedAt} : {}),
    syncState: 'saved',
    createdAt,
    updatedAt,
    transitions: [
      {
        at: updatedAt,
        from: 'baru',
        to: status,
        reason: reason || 'Dimuat dari Cloud Firestore.',
      },
    ],
  };
}

function sameTaskPayload(
  existing: ServerTask,
  input: CreateTaskInput,
): boolean {
  return (
    existing.ownerUid === input.ownerUid &&
    existing.title === input.title &&
    existing.workerId === input.workerId &&
    existing.workerName === input.workerName &&
    existing.isProductionHandoff === input.isProductionHandoff &&
    (existing.result || '') === (input.result || '')
  );
}

/**
 * Starter Tier compatible Firestore REST API v1 store.
 * Uses ZERO Firebase Admin SDK calls for Firestore — every read/write forwards
 * the caller's verified Firebase ID token so firestore.rules strictly apply.
 */
export class FirestoreRestTaskStore implements TaskStoreAdapter {
  public readonly mode = 'firestore-rest' as const;
  public readonly label = FIRESTORE_REST_STORAGE_LABEL;

  private readonly projectId: string;
  private readonly databaseId: string;
  private readonly docBaseUrl: string;
  private readonly docRootPath: string;

  constructor(projectId: string, databaseId: string) {
    this.projectId = projectId;
    this.databaseId = databaseId;
    this.docRootPath = `projects/${projectId}/databases/${databaseId}/documents`;
    this.docBaseUrl = `https://firestore.googleapis.com/v1/${this.docRootPath}`;
  }

  private fullDocName(collection: string, docId: string): string {
    return `${this.docRootPath}/${collection}/${docId}`;
  }

  private async requestJson<T>(
    url: string,
    idToken: string,
    init: RequestInit = {},
  ): Promise<{status: number; data: T | null; error?: FirestoreErrorPayload['error']}> {
    if (!idToken) {
      throw new FirestoreRestError(
        401,
        'UNAUTHORIZED',
        'Token autentikasi Firebase diperlukan untuk operasi Firestore REST.',
      );
    }

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), REST_TIMEOUT_MS);
    try {
      const res = await fetch(url, {
        ...init,
        headers: {
          Authorization: `Bearer ${idToken}`,
          'Content-Type': 'application/json',
          ...((init.headers as Record<string, string>) || {}),
        },
        signal: controller.signal,
      });

      const body = (await res.json().catch(() => null)) as
        | (T & FirestoreErrorPayload)
        | null;

      if (!res.ok) {
        return {
          status: res.status,
          data: null,
          error: body && !Array.isArray(body) ? body.error : undefined,
        };
      }
      return {status: res.status, data: body};
    } catch (err) {
      if (err instanceof FirestoreRestError) throw err;
      throw new FirestoreRestError(
        503,
        'FIRESTORE_UNAVAILABLE',
        'Koneksi ke Cloud Firestore REST API terganggu atau melewati batas waktu.',
      );
    } finally {
      clearTimeout(timer);
    }
  }

  private async getDoc(
    collection: string,
    docId: string,
    idToken: string,
  ): Promise<FirestoreDoc | null> {
    const url = `${this.docBaseUrl}/${encodeURIComponent(collection)}/${encodeURIComponent(docId)}`;
    const res = await this.requestJson<FirestoreDoc>(url, idToken, {method: 'GET'});
    if (res.status === 404) return null;
    if (res.status >= 400 || !res.data) {
      throw mapRestStatus(res.status, res.error?.status);
    }
    return res.data;
  }

  private async queryByOwner(
    collection: string,
    ownerUid: string,
    limitCount: number,
    idToken: string,
  ): Promise<FirestoreDoc[]> {
    const capped = Math.max(1, Math.min(limitCount, MAX_PAGE_SIZE));
    const url = `${this.docBaseUrl}:runQuery`;
    const res = await this.requestJson<FirestoreRunQueryRow[]>(url, idToken, {
      method: 'POST',
      body: JSON.stringify({
        structuredQuery: {
          from: [{collectionId: collection}],
          where: {
            fieldFilter: {
              field: {fieldPath: 'ownerUid'},
              op: 'EQUAL',
              value: {stringValue: ownerUid},
            },
          },
          limit: capped,
        },
      }),
    });
    if (res.status >= 400 || !Array.isArray(res.data)) {
      throw mapRestStatus(res.status, res.error?.status);
    }
    return res.data
      .map((row) => row.document)
      .filter((d): d is FirestoreDoc => Boolean(d && d.name));
  }

  private async commitWrites(
    writes: Array<Record<string, unknown>>,
    idToken: string,
  ): Promise<{ok: true} | {ok: false; status: number; grpcStatus?: string}> {
    const url = `${this.docBaseUrl}:commit`;
    const res = await this.requestJson<{writeResults?: unknown[]}>(url, idToken, {
      method: 'POST',
      body: JSON.stringify({writes}),
    });
    if (res.status >= 400) {
      return {ok: false, status: res.status, grpcStatus: res.error?.status};
    }
    return {ok: true};
  }

  private async ensureBaselineWorkers(
    ownerUid: string,
    idToken: string,
  ): Promise<Worker[]> {
    const existingDocs = await this.queryByOwner(
      'workers',
      ownerUid,
      MAX_PAGE_SIZE,
      idToken,
    );
    if (existingDocs.length > 0) {
      return existingDocs.map(docToWorker);
    }

    // Lazily create deterministic baseline workers once per user (anti-overwrite).
    const baseline = buildBaselineWorkers(ownerUid);
    const writes = baseline.map((w) => ({
      update: {
        name: this.fullDocName('workers', w.docId),
        fields: {
          ownerUid: strVal(ownerUid),
          name: strVal(w.name.slice(0, 80)),
          role: strVal(w.role.slice(0, 80)),
          charter: strVal(w.charter.slice(0, 500)),
          status: strVal(w.status),
          statusReason: strVal(w.statusReason.slice(0, 300)),
        },
      },
      currentDocument: {exists: false},
      updateTransforms: [
        {fieldPath: 'createdAt', setToServerValue: 'REQUEST_TIME'},
        {fieldPath: 'updatedAt', setToServerValue: 'REQUEST_TIME'},
      ],
    }));

    const commitRes = await this.commitWrites(writes, idToken);
    if (!commitRes.ok) {
      // Concurrent seed race — re-read instead of failing
      if (
        commitRes.status === 409 ||
        commitRes.grpcStatus === 'ALREADY_EXISTS' ||
        commitRes.grpcStatus === 'FAILED_PRECONDITION'
      ) {
        const retryDocs = await this.queryByOwner(
          'workers',
          ownerUid,
          MAX_PAGE_SIZE,
          idToken,
        );
        return retryDocs.map(docToWorker);
      }
      throw mapRestStatus(commitRes.status, commitRes.grpcStatus);
    }

    const seededDocs = await this.queryByOwner(
      'workers',
      ownerUid,
      MAX_PAGE_SIZE,
      idToken,
    );
    return seededDocs.map(docToWorker);
  }

  async listWorkers(
    ownerUid: string,
    limit = MAX_PAGE_SIZE,
    idToken = '',
  ): Promise<Worker[]> {
    const capped = Math.max(1, Math.min(limit, MAX_PAGE_SIZE));
    const workers = await this.ensureBaselineWorkers(ownerUid, idToken);
    return workers.slice(0, capped);
  }

  async getWorkerById(
    ownerUid: string,
    id: string,
    idToken = '',
  ): Promise<Worker | null> {
    const doc = await this.getDoc('workers', id, idToken);
    if (!doc) return null;
    const workerOwner = readString(doc.fields || {}, 'ownerUid');
    if (workerOwner !== ownerUid) return null;
    return docToWorker(doc);
  }

  async updateWorkerStatus(
    ownerUid: string,
    id: string,
    status: WorkerStatus,
    statusReason: string,
    idToken = '',
  ): Promise<Worker | null> {
    const existing = await this.getDoc('workers', id, idToken);
    if (!existing) return null;
    if (readString(existing.fields || {}, 'ownerUid') !== ownerUid) return null;

    const cleanReason = statusReason.trim().slice(0, 300) || `Diubah ke ${status}.`;
    const commitRes = await this.commitWrites(
      [
        {
          update: {
            name: this.fullDocName('workers', id),
            fields: {
              status: strVal(status),
              statusReason: strVal(cleanReason),
            },
          },
          updateMask: {fieldPaths: ['status', 'statusReason']},
          currentDocument: {exists: true},
          updateTransforms: [
            {fieldPath: 'updatedAt', setToServerValue: 'REQUEST_TIME'},
          ],
        },
      ],
      idToken,
    );

    if (!commitRes.ok) {
      throw mapRestStatus(commitRes.status, commitRes.grpcStatus);
    }

    const updated = await this.getDoc('workers', id, idToken);
    return updated ? docToWorker(updated) : null;
  }

  async listTasks(
    ownerUid: string,
    limit = MAX_PAGE_SIZE,
    idToken = '',
  ): Promise<{tasks: ServerTask[]; hasMore: boolean}> {
    const capped = Math.max(1, Math.min(limit, MAX_PAGE_SIZE));
    const docs = await this.queryByOwner('tasks', ownerUid, MAX_PAGE_SIZE, idToken);
    const active = docs
      .map(docToServerTask)
      .filter((t) => !t.deletedAt)
      .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
    return {
      tasks: active.slice(0, capped),
      hasMore: active.length > capped,
    };
  }

  async getTaskById(
    ownerUid: string,
    id: string,
    idToken = '',
  ): Promise<ServerTask | null> {
    const doc = await this.getDoc('tasks', id, idToken);
    if (!doc) return null;
    const task = docToServerTask(doc);
    if (task.ownerUid !== ownerUid || task.deletedAt) return null;
    return task;
  }

  async createTaskIdempotent(
    input: CreateTaskInput,
    _payloadHash: string,
    idToken = '',
  ): Promise<CreateTaskResult> {
    // Deterministic doc ID guarantees persistent cross-restart idempotency in Firestore
    const docId = makeDeterministicTaskDocId(input.ownerUid, input.idempotencyKey);

    const existingDoc = await this.getDoc('tasks', docId, idToken);
    if (existingDoc) {
      const existingTask = docToServerTask(existingDoc);
      if (!sameTaskPayload(existingTask, input)) {
        return {ok: false, conflict: true};
      }
      return {ok: true, task: existingTask, replayed: true};
    }

    const fields: Record<string, FirestoreValue> = {
      ownerUid: strVal(input.ownerUid),
      idempotencyKey: strVal(input.idempotencyKey.slice(0, 128)),
      title: strVal(input.title.slice(0, 240)),
      workerId: strVal(input.workerId.slice(0, 128)),
      workerName: strVal(input.workerName.slice(0, 80)),
      status: strVal(input.status),
      reason: strVal(input.reason.slice(0, 500)),
      tier: strVal(input.tier),
      decision: strVal(input.decision),
      isProductionHandoff: boolVal(input.isProductionHandoff),
      qcStatus: strVal(input.qcStatus),
    };
    if (input.result !== undefined && input.result !== '') {
      fields.result = strVal(input.result.slice(0, 1200));
    }

    const commitRes = await this.commitWrites(
      [
        {
          update: {
            name: this.fullDocName('tasks', docId),
            fields,
          },
          currentDocument: {exists: false},
          updateTransforms: [
            {fieldPath: 'createdAt', setToServerValue: 'REQUEST_TIME'},
            {fieldPath: 'updatedAt', setToServerValue: 'REQUEST_TIME'},
          ],
        },
      ],
      idToken,
    );

    if (!commitRes.ok) {
      // Handle concurrent idempotent race atomically
      if (
        commitRes.status === 409 ||
        commitRes.grpcStatus === 'ALREADY_EXISTS' ||
        commitRes.grpcStatus === 'FAILED_PRECONDITION'
      ) {
        const raced = await this.getDoc('tasks', docId, idToken);
        if (raced) {
          const racedTask = docToServerTask(raced);
          if (!sameTaskPayload(racedTask, input)) {
            return {ok: false, conflict: true};
          }
          return {ok: true, task: racedTask, replayed: true};
        }
      }
      throw mapRestStatus(commitRes.status, commitRes.grpcStatus);
    }

    const createdDoc = await this.getDoc('tasks', docId, idToken);
    if (!createdDoc) {
      throw new FirestoreRestError(
        502,
        'FIRESTORE_READBACK_FAILED',
        'Tugas berhasil ditulis tetapi gagal dibaca kembali dari Firestore.',
      );
    }

    // Best-effort append-only audit entry for newly created task (never on GET)
    void this.appendAuditEntry(
      input.ownerUid,
      {
        kind: input.decision === 'DENY' ? 'policy' : 'task',
        input: input.title,
        decision: input.decision,
        tier: input.tier,
        reasonCode: input.decision === 'DENY' ? 'POLICY_DENY' : 'TASK_CREATED',
        reason: input.reason,
      },
      idToken,
    ).catch(() => {});

    return {ok: true, task: docToServerTask(createdDoc), replayed: false};
  }

  async updateTask(
    ownerUid: string,
    id: string,
    patch: UpdateTaskInput,
    idToken = '',
  ): Promise<ServerTask | null> {
    const existing = await this.getTaskById(ownerUid, id, idToken);
    if (!existing) return null;

    const fields: Record<string, FirestoreValue> = {};
    const fieldPaths: string[] = [];

    if (patch.title !== undefined) {
      fields.title = strVal(patch.title.slice(0, 240));
      fieldPaths.push('title');
    }
    if (patch.status !== undefined) {
      fields.status = strVal(patch.status);
      fieldPaths.push('status');
    }
    if (patch.reason !== undefined) {
      fields.reason = strVal(patch.reason.slice(0, 500));
      fieldPaths.push('reason');
    }
    if (patch.result !== undefined) {
      fields.result = strVal(patch.result.slice(0, 1200));
      fieldPaths.push('result');
    }
    if (patch.qcStatus !== undefined) {
      fields.qcStatus = strVal(patch.qcStatus);
      fieldPaths.push('qcStatus');
    }
    if (patch.qcWorkerId !== undefined) {
      fields.qcWorkerId = strVal(patch.qcWorkerId.slice(0, 128));
      fieldPaths.push('qcWorkerId');
    }
    if (patch.qcWorkerName !== undefined) {
      fields.qcWorkerName = strVal(patch.qcWorkerName.slice(0, 80));
      fieldPaths.push('qcWorkerName');
    }
    if (patch.qcEvidence !== undefined) {
      fields.qcEvidence = strVal(patch.qcEvidence.slice(0, 500));
      fieldPaths.push('qcEvidence');
    }
    if (patch.qcNote !== undefined) {
      fields.qcNote = strVal(patch.qcNote.slice(0, 500));
      fieldPaths.push('qcNote');
    }

    if (fieldPaths.length === 0) return existing;

    const commitRes = await this.commitWrites(
      [
        {
          update: {
            name: this.fullDocName('tasks', id),
            fields,
          },
          updateMask: {fieldPaths},
          currentDocument: {exists: true},
          updateTransforms: [
            {fieldPath: 'updatedAt', setToServerValue: 'REQUEST_TIME'},
          ],
        },
      ],
      idToken,
    );

    if (!commitRes.ok) {
      throw mapRestStatus(commitRes.status, commitRes.grpcStatus);
    }

    const updated = await this.getDoc('tasks', id, idToken);
    return updated ? docToServerTask(updated) : null;
  }

  async softDeleteTask(
    ownerUid: string,
    id: string,
    idToken = '',
  ): Promise<ServerTask | null> {
    const existing = await this.getTaskById(ownerUid, id, idToken);
    if (!existing) return null;

    const commitRes = await this.commitWrites(
      [
        {
          update: {
            name: this.fullDocName('tasks', id),
            fields: {},
          },
          updateMask: {fieldPaths: []},
          currentDocument: {exists: true},
          updateTransforms: [
            {fieldPath: 'deletedAt', setToServerValue: 'REQUEST_TIME'},
            {fieldPath: 'updatedAt', setToServerValue: 'REQUEST_TIME'},
          ],
        },
      ],
      idToken,
    );

    if (!commitRes.ok) {
      throw mapRestStatus(commitRes.status, commitRes.grpcStatus);
    }

    return {
      ...existing,
      deletedAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    };
  }

  async appendAuditEntry(
    ownerUid: string,
    entry: {
      kind: 'routing' | 'policy' | 'qc' | 'task';
      input: string;
      decision: PolicyDecision;
      tier?: RouteTier;
      reasonCode: string;
      reason: string;
    },
    idToken: string,
  ): Promise<void> {
    const auditId = `aud-${crypto.randomUUID().slice(0, 12)}`;
    const fields: Record<string, FirestoreValue> = {
      ownerUid: strVal(ownerUid),
      kind: strVal(entry.kind),
      input: strVal(entry.input.trim().slice(0, 500) || '-'),
      decision: strVal(entry.decision),
      reasonCode: strVal(entry.reasonCode.trim().slice(0, 80) || 'UNKNOWN'),
      reason: strVal(entry.reason.trim().slice(0, 500) || '-'),
    };
    if (entry.tier) fields.tier = strVal(entry.tier);

    const commitRes = await this.commitWrites(
      [
        {
          update: {
            name: this.fullDocName('audit', auditId),
            fields,
          },
          currentDocument: {exists: false},
          updateTransforms: [
            {fieldPath: 'createdAt', setToServerValue: 'REQUEST_TIME'},
          ],
        },
      ],
      idToken,
    );
    if (!commitRes.ok) {
      throw mapRestStatus(commitRes.status, commitRes.grpcStatus);
    }
  }
}
