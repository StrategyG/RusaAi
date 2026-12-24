import type {ChatMessage, ChatSession, TaskStatus, WorkerTask} from '../types/rusa';

const QUEUE_KEY = 'rusaai_offline_sync_queue_v6';

export type OfflineSyncJob =
  | {
      id: string;
      kind: 'task_create';
      idempotencyKey: string;
      itemId: string;
      task: WorkerTask;
      enqueuedAt: number;
    }
  | {
      id: string;
      kind: 'task_transition';
      idempotencyKey: string;
      itemId: string;
      status: TaskStatus;
      reason: string;
      enqueuedAt: number;
    }
  | {
      id: string;
      kind: 'task_soft_delete';
      idempotencyKey: string;
      itemId: string;
      enqueuedAt: number;
    }
  | {
      id: string;
      kind: 'chat_message';
      idempotencyKey: string;
      itemId: string;
      session: ChatSession;
      message: ChatMessage;
      enqueuedAt: number;
    };

export function loadOfflineQueue(): OfflineSyncJob[] {
  try {
    const raw = localStorage.getItem(QUEUE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as OfflineSyncJob[]) : [];
  } catch {
    return [];
  }
}

export function saveOfflineQueue(queue: OfflineSyncJob[]): void {
  try {
    localStorage.setItem(QUEUE_KEY, JSON.stringify(queue.slice(-100)));
  } catch {
    // Ignore storage quota failures silently
  }
}

export function enqueueOfflineJob(
  queue: OfflineSyncJob[],
  job: OfflineSyncJob,
): OfflineSyncJob[] {
  if (queue.some((q) => q.idempotencyKey === job.idempotencyKey)) {
    return queue; // Prevent duplicate enqueue
  }
  const next = [...queue, job].slice(-100);
  saveOfflineQueue(next);
  return next;
}

export function dequeueOfflineJob(
  queue: OfflineSyncJob[],
  idempotencyKey: string,
): OfflineSyncJob[] {
  const next = queue.filter((q) => q.idempotencyKey !== idempotencyKey);
  saveOfflineQueue(next);
  return next;
}
