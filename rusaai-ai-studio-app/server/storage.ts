import crypto from 'node:crypto';
import type {
  PolicyDecision,
  RouteTier,
  TaskStatus,
  Worker,
  WorkerStatus,
  WorkerTask,
} from '../src/types/rusa.ts';

export const PREVIEW_STORAGE_LABEL =
  'Backend pratinjau — data sementara, reset saat server restart';

export const MAX_PAGE_SIZE = 50;
const MAX_TASKS_PER_USER = 250;

export interface CreateTaskInput {
  ownerUid: string;
  title: string;
  workerId: string;
  workerName: string;
  status: TaskStatus;
  reason: string;
  tier: RouteTier;
  decision: PolicyDecision;
  isProductionHandoff: boolean;
  qcStatus: 'belum-perlu' | 'menunggu-qc' | 'lolos' | 'ditolak';
  result?: string;
  idempotencyKey: string;
}

export interface UpdateTaskInput {
  title?: string;
  status?: TaskStatus;
  reason?: string;
  result?: string;
  qcStatus?: 'belum-perlu' | 'menunggu-qc' | 'lolos' | 'ditolak';
  qcWorkerId?: string;
  qcWorkerName?: string;
  qcEvidence?: string;
  qcNote?: string;
}

export type ServerTask = WorkerTask & {
  ownerUid: string;
  idempotencyKey: string;
  result?: string;
  deletedAt?: string;
};

interface IdempotencyRecord {
  taskId: string;
  payloadHash: string;
  createdAt: number;
}

export type CreateTaskResult =
  | {ok: true; task: ServerTask; replayed: boolean}
  | {ok: false; conflict: true};

export interface TaskStoreAdapter {
  readonly mode: 'memory' | 'firestore-rest';
  readonly label: string;
  listWorkers(ownerUid: string, limit?: number, idToken?: string): Promise<Worker[]>;
  getWorkerById(
    ownerUid: string,
    id: string,
    idToken?: string,
  ): Promise<Worker | null>;
  updateWorkerStatus(
    ownerUid: string,
    id: string,
    status: WorkerStatus,
    statusReason: string,
    idToken?: string,
  ): Promise<Worker | null>;
  listTasks(
    ownerUid: string,
    limit?: number,
    idToken?: string,
  ): Promise<{tasks: ServerTask[]; hasMore: boolean}>;
  getTaskById(
    ownerUid: string,
    id: string,
    idToken?: string,
  ): Promise<ServerTask | null>;
  createTaskIdempotent(
    input: CreateTaskInput,
    payloadHash: string,
    idToken?: string,
  ): Promise<CreateTaskResult>;
  updateTask(
    ownerUid: string,
    id: string,
    patch: UpdateTaskInput,
    idToken?: string,
  ): Promise<ServerTask | null>;
  softDeleteTask(
    ownerUid: string,
    id: string,
    idToken?: string,
  ): Promise<ServerTask | null>;
}

function makeServerId(prefix: string): string {
  return `${prefix}-${crypto.randomUUID().slice(0, 12)}`;
}

function buildBaselineWorkers(now: string): Worker[] {
  return [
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
}

function cloneTask(t: ServerTask): ServerTask {
  return {
    ...t,
    transitions: t.transitions.map((tr) => ({...tr})),
  };
}

export class InMemoryTaskStore implements TaskStoreAdapter {
  public readonly mode = 'memory' as const;
  public readonly label = PREVIEW_STORAGE_LABEL;

  private workersByUser = new Map<string, Worker[]>();
  private tasksByUser = new Map<string, ServerTask[]>();
  private idempotencyMap = new Map<string, IdempotencyRecord>();

  private ensureUserWorkspace(ownerUid: string): {
    workers: Worker[];
    tasks: ServerTask[];
  } {
    let workers = this.workersByUser.get(ownerUid);
    if (!workers) {
      workers = buildBaselineWorkers(new Date().toISOString());
      this.workersByUser.set(ownerUid, workers);
    }
    let tasks = this.tasksByUser.get(ownerUid);
    if (!tasks) {
      const now = new Date().toISOString();
      tasks = [
        {
          id: 'task-seed-1',
          ownerUid,
          idempotencyKey: `seed-${ownerUid}-1`,
          title: 'Verifikasi baseline health komponen lokal',
          workerId: 'worker-produksi',
          workerName: 'Produksi',
          status: 'completed',
          reason: 'Selesai: pemeriksaan health lokal T0 bersifat baca-saja.',
          result: 'Pemeriksaan T0 selesai; menunggu QC worker terpisah + bukti.',
          tier: 'T0',
          decision: 'ALLOW',
          isProductionHandoff: true,
          qcStatus: 'menunggu-qc',
          createdAt: now,
          updatedAt: now,
          transitions: [
            {
              at: now,
              from: 'baru',
              to: 'queued',
              reason: 'Dibuat sebagai contoh baseline handoff produksi lokal.',
            },
            {
              at: now,
              from: 'queued',
              to: 'completed',
              reason: 'Pemeriksaan T0 selesai; menunggu QC worker terpisah + bukti.',
            },
          ],
        },
      ];
      this.tasksByUser.set(ownerUid, tasks);
    }
    return {workers, tasks};
  }

  async listWorkers(ownerUid: string, limit = MAX_PAGE_SIZE): Promise<Worker[]> {
    const capped = Math.max(1, Math.min(limit, MAX_PAGE_SIZE));
    const {workers} = this.ensureUserWorkspace(ownerUid);
    return workers.slice(0, capped).map((w) => ({...w}));
  }

  async getWorkerById(ownerUid: string, id: string): Promise<Worker | null> {
    const {workers} = this.ensureUserWorkspace(ownerUid);
    const found = workers.find((w) => w.id === id);
    return found ? {...found} : null;
  }

  async updateWorkerStatus(
    ownerUid: string,
    id: string,
    status: WorkerStatus,
    statusReason: string,
  ): Promise<Worker | null> {
    const {workers} = this.ensureUserWorkspace(ownerUid);
    const idx = workers.findIndex((w) => w.id === id);
    if (idx === -1) return null;
    workers[idx] = {
      ...workers[idx],
      status,
      statusReason,
    };
    return {...workers[idx]};
  }

  async listTasks(
    ownerUid: string,
    limit = MAX_PAGE_SIZE,
  ): Promise<{tasks: ServerTask[]; hasMore: boolean}> {
    const capped = Math.max(1, Math.min(limit, MAX_PAGE_SIZE));
    const {tasks} = this.ensureUserWorkspace(ownerUid);
    const active = tasks.filter((t) => !t.deletedAt);
    return {
      tasks: active.slice(0, capped).map(cloneTask),
      hasMore: active.length > capped,
    };
  }

  async getTaskById(ownerUid: string, id: string): Promise<ServerTask | null> {
    const {tasks} = this.ensureUserWorkspace(ownerUid);
    const found = tasks.find((t) => t.id === id && !t.deletedAt);
    return found ? cloneTask(found) : null;
  }

  async createTaskIdempotent(
    input: CreateTaskInput,
    payloadHash: string,
  ): Promise<CreateTaskResult> {
    const {tasks} = this.ensureUserWorkspace(input.ownerUid);
    const idemKey = `${input.ownerUid}:${input.idempotencyKey}`;
    const existingRecord = this.idempotencyMap.get(idemKey);
    if (existingRecord) {
      if (existingRecord.payloadHash !== payloadHash) {
        return {ok: false, conflict: true};
      }
      const existingTask = tasks.find((t) => t.id === existingRecord.taskId);
      if (existingTask) {
        return {ok: true, task: cloneTask(existingTask), replayed: true};
      }
    }

    const now = new Date().toISOString();
    const task: ServerTask = {
      id: makeServerId('task'),
      ownerUid: input.ownerUid,
      idempotencyKey: input.idempotencyKey,
      title: input.title,
      workerId: input.workerId,
      workerName: input.workerName,
      status: input.status,
      reason: input.reason,
      result: input.result,
      tier: input.tier,
      decision: input.decision,
      isProductionHandoff: input.isProductionHandoff,
      qcStatus: input.qcStatus,
      createdAt: now,
      updatedAt: now,
      transitions: [
        {
          at: now,
          from: 'baru',
          to: input.status,
          reason: input.reason,
        },
      ],
    };

    const nextList = [task, ...tasks].slice(0, MAX_TASKS_PER_USER);
    this.tasksByUser.set(input.ownerUid, nextList);
    this.idempotencyMap.set(idemKey, {
      taskId: task.id,
      payloadHash,
      createdAt: Date.now(),
    });

    // Cap idempotency cache size
    if (this.idempotencyMap.size > 4000) {
      const oldestKey = this.idempotencyMap.keys().next().value;
      if (oldestKey) this.idempotencyMap.delete(oldestKey);
    }

    return {ok: true, task: cloneTask(task), replayed: false};
  }

  async updateTask(
    ownerUid: string,
    id: string,
    patch: UpdateTaskInput,
  ): Promise<ServerTask | null> {
    const {tasks} = this.ensureUserWorkspace(ownerUid);
    const idx = tasks.findIndex((t) => t.id === id && !t.deletedAt);
    if (idx === -1) return null;
    const prev = tasks[idx];
    const now = new Date().toISOString();
    const nextStatus = patch.status ?? prev.status;
    const transitionReason =
      patch.reason ?? `Status diperbarui dari ${prev.status} ke ${nextStatus}.`;

    const nextTransitions =
      patch.status && patch.status !== prev.status
        ? [
            ...prev.transitions,
            {at: now, from: prev.status, to: nextStatus, reason: transitionReason},
          ].slice(-40)
        : prev.transitions;

    const updated: ServerTask = {
      ...prev,
      title: patch.title ?? prev.title,
      status: nextStatus,
      reason: patch.reason ?? prev.reason,
      result: patch.result !== undefined ? patch.result : prev.result,
      qcStatus: patch.qcStatus ?? prev.qcStatus,
      qcWorkerId: patch.qcWorkerId ?? prev.qcWorkerId,
      qcWorkerName: patch.qcWorkerName ?? prev.qcWorkerName,
      qcEvidence: patch.qcEvidence ?? prev.qcEvidence,
      qcNote: patch.qcNote ?? prev.qcNote,
      updatedAt: now,
      transitions: nextTransitions,
    };

    tasks[idx] = updated;
    return cloneTask(updated);
  }

  async softDeleteTask(ownerUid: string, id: string): Promise<ServerTask | null> {
    const {tasks} = this.ensureUserWorkspace(ownerUid);
    const idx = tasks.findIndex((t) => t.id === id && !t.deletedAt);
    if (idx === -1) return null;
    const now = new Date().toISOString();
    tasks[idx] = {
      ...tasks[idx],
      deletedAt: now,
      updatedAt: now,
    };
    return cloneTask(tasks[idx]);
  }
}

export function createTaskStore(): TaskStoreAdapter {
  // Starter Tier / Spark projects cannot grant IAM roles/datastore.user to Admin SDK.
  // Backend isolates preview memory strictly per verified ownerUid.
  return new InMemoryTaskStore();
}
