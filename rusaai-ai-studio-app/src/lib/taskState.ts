import type {TaskStatus} from '../types/rusa';

export const VALID_TASK_STATUSES: readonly TaskStatus[] = [
  'queued',
  'running',
  'waiting',
  'completed',
  'failed',
  'cancelled',
] as const;

export const TERMINAL_TASK_STATUSES: ReadonlySet<TaskStatus> = new Set([
  'completed',
  'cancelled',
]);

/**
 * Exact V6 allowed task status transition graph:
 * - queued -> running | cancelled
 * - running -> waiting | completed | failed | cancelled
 * - waiting -> queued | running | cancelled
 * - failed -> queued
 * - completed & cancelled are final (no outgoing transitions)
 */
export const ALLOWED_TASK_TRANSITIONS: Record<TaskStatus, readonly TaskStatus[]> = {
  queued: ['running', 'cancelled'],
  running: ['waiting', 'completed', 'failed', 'cancelled'],
  waiting: ['queued', 'running', 'cancelled'],
  failed: ['queued'],
  completed: [],
  cancelled: [],
};

export function canTransitionTaskStatus(
  from: TaskStatus,
  to: TaskStatus,
): boolean {
  if (from === to) return true;
  return ALLOWED_TASK_TRANSITIONS[from]?.includes(to) ?? false;
}

export function getAllowedNextStatuses(from: TaskStatus): readonly TaskStatus[] {
  return ALLOWED_TASK_TRANSITIONS[from] ?? [];
}

export function isTerminalTaskStatus(status: TaskStatus): boolean {
  return TERMINAL_TASK_STATUSES.has(status);
}

export function getTaskStatusLabelId(status: TaskStatus): string {
  switch (status) {
    case 'queued':
      return 'Antre';
    case 'running':
      return 'Berjalan';
    case 'waiting':
      return 'Menunggu';
    case 'completed':
      return 'Selesai (final)';
    case 'failed':
      return 'Gagal';
    case 'cancelled':
      return 'Dibatalkan (final)';
  }
}

export function makeDeterministicId(prefix: string, raw: string): string {
  const safe = raw.replace(/[^a-zA-Z0-9_-]/g, '-').slice(0, 96);
  return `${prefix}-${safe || 'item'}`;
}

export function normalizeTaskText(raw: string): string {
  return raw.trim().toLowerCase().replace(/\s+/g, ' ');
}

export function buildTaskFingerprint(workerName: string, title: string): string {
  return `${normalizeTaskText(workerName)}::${normalizeTaskText(title)}`;
}

/**
 * Pure, cross-browser/Node deterministic FNV-1a 64-bit hash (2x32) for payload-based
 * Idempotency-Key. Identical (workerName + title) ALWAYS yields the exact same key
 * across repeated chat sends, refreshes, or tabs (<= 128 safe chars).
 */
export function buildTaskPayloadIdempotencyKey(
  workerName: string,
  title: string,
): string {
  const normalized = buildTaskFingerprint(workerName, title);
  let h1 = 0x811c9dc5;
  let h2 = 0x01000193;
  for (let i = 0; i < normalized.length; i += 1) {
    const code = normalized.charCodeAt(i);
    h1 ^= code;
    h1 = Math.imul(h1, 0x01000193);
    h2 ^= code + i;
    h2 = Math.imul(h2, 0x85ebca6b);
  }
  const part1 = (h1 >>> 0).toString(16).padStart(8, '0');
  const part2 = (h2 >>> 0).toString(16).padStart(8, '0');
  const workerSlug = normalizeTaskText(workerName)
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 20) || 'worker';
  const titleSlug = normalizeTaskText(title)
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 40) || 'task';
  return `task-${workerSlug}-${titleSlug}-${part1}${part2}`;
}

