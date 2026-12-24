import {
  collection,
  doc,
  getDoc,
  getDocs,
  limit,
  query,
  serverTimestamp,
  setDoc,
  Timestamp,
  updateDoc,
  where,
} from 'firebase/firestore';
import type {
  ChatMessage,
  ChatSession,
  PolicyDecision,
  ProjectItem,
  RouteTier,
  ScheduleItem,
  TaskStatus,
  Worker,
  WorkerStatus,
  WorkerTask,
} from '../types/rusa';
import {db, handleFirestoreError, OperationType} from './firebase';
import {
  buildTaskFingerprint,
  makeDeterministicId,
  normalizeTaskText,
} from './taskState';

const SAFE_ID_PATTERN = /[^a-zA-Z0-9_-]/g;
export const FIRESTORE_PAGE_LIMIT = 50;

export interface AuditRecord {
  id: string;
  kind: 'routing' | 'policy' | 'qc' | 'task';
  input: string;
  decision: PolicyDecision;
  tier?: RouteTier;
  reasonCode: string;
  reason: string;
  createdAt: string;
}

function toSafeDocId(raw: string, fallbackPrefix: string): string {
  const cleaned = raw.replace(SAFE_ID_PATTERN, '-').slice(0, 110);
  if (cleaned.length >= 1) return cleaned;
  return `${fallbackPrefix}-${Date.now()}`;
}

function ensurePrefixedId(prefix: string, raw: string): string {
  const cleaned = raw.replace(SAFE_ID_PATTERN, '-');
  if (cleaned.startsWith(`${prefix}-`) || /^t-[a-f0-9]{24}$/.test(cleaned)) {
    return cleaned.slice(0, 110);
  }
  return makeDeterministicId(prefix, cleaned);
}

function clamp(text: string, max: number): string {
  return text.trim().slice(0, max);
}

function toIso(val: unknown): string {
  if (val instanceof Timestamp) return val.toDate().toISOString();
  if (typeof val === 'string') return val;
  if (val instanceof Date) return val.toISOString();
  return new Date().toISOString();
}

export async function listFirestoreWorkers(uid: string): Promise<Worker[]> {
  const path = 'workers';
  try {
    const q = query(
      collection(db, path),
      where('ownerUid', '==', uid),
      limit(FIRESTORE_PAGE_LIMIT),
    );
    const snap = await getDocs(q);
    return snap.docs.map((d) => {
      const data = d.data();
      return {
        id: d.id,
        name: String(data.name || ''),
        role: String(data.role || ''),
        charter: String(data.charter || ''),
        status: (data.status as WorkerStatus) || 'siap',
        statusReason: String(data.statusReason || ''),
        ...(data.isProjectAgent ? {isProjectAgent: true} : {}),
        ...(data.projectId ? {projectId: String(data.projectId)} : {}),
        ...(data.permission === 'Baca saja' || data.permission === 'Tulis lokal'
          ? {permission: data.permission}
          : {}),
        createdAt: toIso(data.createdAt),
      };
    });
  } catch (error) {
    handleFirestoreError(error, OperationType.LIST, path);
  }
}

export async function createFirestoreWorker(
  uid: string,
  worker: Worker,
): Promise<void> {
  const id = toSafeDocId(worker.id, 'worker');
  const path = `workers/${id}`;
  try {
    const ref = doc(db, 'workers', id);
    const existing = await getDoc(ref);
    if (existing.exists()) return; // Anti-overwrite
    const payload: Record<string, unknown> = {
      ownerUid: uid,
      name: clamp(worker.name, 80) || 'Worker',
      role: clamp(worker.role, 80) || 'Umum',
      charter: clamp(worker.charter, 500) || 'Sub-chat lokal.',
      status: worker.status,
      statusReason: clamp(worker.statusReason, 300) || 'Siap.',
      createdAt: serverTimestamp(),
      updatedAt: serverTimestamp(),
    };
    if (worker.isProjectAgent !== undefined) {
      payload.isProjectAgent = Boolean(worker.isProjectAgent);
    }
    if (worker.projectId) {
      payload.projectId = toSafeDocId(worker.projectId, 'proj');
    }
    if (worker.permission) {
      payload.permission = worker.permission;
    }
    await setDoc(ref, payload);
  } catch (error) {
    handleFirestoreError(error, OperationType.CREATE, path);
  }
}

export async function updateFirestoreWorkerStatus(
  workerId: string,
  status: WorkerStatus,
  statusReason: string,
): Promise<void> {
  const id = toSafeDocId(workerId, 'worker');
  const path = `workers/${id}`;
  try {
    const ref = doc(db, 'workers', id);
    const snap = await getDoc(ref);
    if (!snap.exists()) return; // Do not throw PERMISSION_DENIED on local-only worker IDs
    await updateDoc(ref, {
      status,
      statusReason: clamp(statusReason, 300) || `Diubah ke ${status}.`,
      updatedAt: serverTimestamp(),
    });
  } catch (error) {
    handleFirestoreError(error, OperationType.UPDATE, path);
  }
}

export async function listFirestoreTasks(uid: string): Promise<WorkerTask[]> {
  const path = 'tasks';
  try {
    const q = query(
      collection(db, path),
      where('ownerUid', '==', uid),
      limit(FIRESTORE_PAGE_LIMIT),
    );
    const snap = await getDocs(q);
    return snap.docs
      .filter((d) => !d.data().deletedAt) // Exclude soft-deleted
      .map((d) => {
        const data = d.data();
        const createdAt = toIso(data.createdAt);
        const updatedAt = toIso(data.updatedAt);
        const task: WorkerTask = {
          id: d.id,
          ownerUid: uid,
          title: String(data.title || ''),
          workerId: String(data.workerId || ''),
          workerName: String(data.workerName || ''),
          status: (data.status as TaskStatus) || 'queued',
          reason: String(data.reason || ''),
          ...(data.result !== undefined ? {result: String(data.result)} : {}),
          ...(data.idempotencyKey
            ? {idempotencyKey: String(data.idempotencyKey)}
            : {}),
          tier: (data.tier as RouteTier) || 'T1',
          decision: (data.decision as PolicyDecision) || 'ALLOW',
          isProductionHandoff: Boolean(data.isProductionHandoff),
          qcStatus:
            (data.qcStatus as WorkerTask['qcStatus']) || 'belum-perlu',
          ...(data.qcWorkerId ? {qcWorkerId: String(data.qcWorkerId)} : {}),
          ...(data.qcWorkerName ? {qcWorkerName: String(data.qcWorkerName)} : {}),
          ...(data.qcEvidence ? {qcEvidence: String(data.qcEvidence)} : {}),
          ...(data.qcNote ? {qcNote: String(data.qcNote)} : {}),
          syncState: 'saved',
          createdAt,
          updatedAt,
          transitions: [
            {
              at: updatedAt,
              from: 'baru',
              to: (data.status as TaskStatus) || 'queued',
              reason: String(data.reason || 'Dimuat dari Firestore.'),
            },
          ],
        };
        return task;
      })
      .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
  } catch (error) {
    handleFirestoreError(error, OperationType.LIST, path);
  }
}

export async function createFirestoreTask(
  uid: string,
  task: WorkerTask,
): Promise<void> {
  const id = toSafeDocId(task.id, 'task');
  const path = `tasks/${id}`;
  try {
    const ref = doc(db, 'tasks', id);
    const existing = await getDoc(ref);
    if (existing.exists()) return; // Idempotent / anti-overwrite
    const safeInitialStatus: TaskStatus =
      task.status === 'running' || task.status === 'cancelled'
        ? task.status
        : 'queued';
    const payload: Record<string, unknown> = {
      ownerUid: uid,
      title: clamp(task.title, 240) || 'Tugas baru',
      workerId: toSafeDocId(task.workerId, 'worker'),
      workerName: clamp(task.workerName, 80) || 'Worker',
      status: safeInitialStatus,
      reason: clamp(task.reason, 500) || 'Dicatat ke Firestore.',
      tier: task.tier,
      decision: task.decision,
      isProductionHandoff: Boolean(task.isProductionHandoff),
      qcStatus: task.qcStatus,
      createdAt: serverTimestamp(),
      updatedAt: serverTimestamp(),
    };
    if (task.result !== undefined && task.result !== '') {
      payload.result = clamp(task.result, 1200);
    }
    if (task.idempotencyKey) {
      payload.idempotencyKey = clamp(task.idempotencyKey, 128);
    }
    await setDoc(ref, payload);
  } catch (error) {
    handleFirestoreError(error, OperationType.CREATE, path);
  }
}

export async function updateFirestoreTask(
  taskId: string,
  patch: {
    status: TaskStatus;
    reason: string;
    result?: string;
    qcStatus?: WorkerTask['qcStatus'];
    qcWorkerId?: string;
    qcWorkerName?: string;
    qcEvidence?: string;
    qcNote?: string;
  },
): Promise<void> {
  const id = toSafeDocId(taskId, 'task');
  const path = `tasks/${id}`;
  try {
    const payload: Record<string, unknown> = {
      status: patch.status,
      reason: clamp(patch.reason, 500) || `Status diubah ke ${patch.status}.`,
      updatedAt: serverTimestamp(),
    };
    if (patch.result !== undefined) {
      payload.result = clamp(patch.result, 1200);
    }
    if (patch.qcStatus && patch.qcWorkerId) {
      payload.qcStatus = patch.qcStatus;
      payload.qcWorkerId = toSafeDocId(patch.qcWorkerId, 'worker');
      if (patch.qcWorkerName) payload.qcWorkerName = clamp(patch.qcWorkerName, 80);
      if (patch.qcEvidence !== undefined) payload.qcEvidence = clamp(patch.qcEvidence, 500);
      if (patch.qcNote !== undefined) payload.qcNote = clamp(patch.qcNote, 500);
    }
    const ref = doc(db, 'tasks', id);
    const snap = await getDoc(ref);
    if (!snap.exists()) return; // Skip missing local-only task IDs safely
    await updateDoc(ref, payload);
  } catch (error) {
    handleFirestoreError(error, OperationType.UPDATE, path);
  }
}

/** Soft-delete only (never hard-deletes). */
export async function softDeleteFirestoreTask(taskId: string): Promise<void> {
  const id = toSafeDocId(taskId, 'task');
  const path = `tasks/${id}`;
  try {
    const ref = doc(db, 'tasks', id);
    const snap = await getDoc(ref);
    if (!snap.exists()) return;
    await updateDoc(ref, {
      deletedAt: serverTimestamp(),
      updatedAt: serverTimestamp(),
    });
  } catch (error) {
    handleFirestoreError(error, OperationType.UPDATE, path);
  }
}

export async function upsertFirestoreChat(
  uid: string,
  session: ChatSession,
): Promise<void> {
  const id = toSafeDocId(session.id, 'chat');
  const path = `chats/${id}`;
  const ref = doc(db, 'chats', id);
  const lastMsg = session.messages[session.messages.length - 1];
  const snippet = lastMsg
    ? clamp(lastMsg.summary || lastMsg.content, 200)
    : 'Chat kosong';
  const title = clamp(session.title, 120) || 'Orchestrator';
  const messageCount = Math.min(session.messages.length, 10000);
  try {
    const snap = await getDoc(ref);
    if (snap.exists()) {
      await updateDoc(ref, {
        title,
        lastSnippet: snippet,
        messageCount,
        updatedAt: serverTimestamp(),
      });
    } else {
      await setDoc(ref, {
        ownerUid: uid,
        title,
        lastSnippet: snippet,
        messageCount,
        createdAt: serverTimestamp(),
        updatedAt: serverTimestamp(),
      });
    }
  } catch (error) {
    handleFirestoreError(error, OperationType.WRITE, path);
  }
}

export async function appendFirestoreChatMessage(
  uid: string,
  chatId: string,
  message: ChatMessage,
): Promise<void> {
  const safeChatId = toSafeDocId(chatId, 'chat');
  const safeMsgId = toSafeDocId(message.id, 'msg');
  const path = `chats/${safeChatId}/messages/${safeMsgId}`;
  try {
    const ref = doc(db, 'chats', safeChatId, 'messages', safeMsgId);
    const existing = await getDoc(ref);
    if (existing.exists()) return; // Idempotent / anti-overwrite
    const payload: Record<string, unknown> = {
      ownerUid: uid,
      role: message.role,
      content: clamp(message.content, 4000) || '(kosong)',
      createdAt: serverTimestamp(),
    };
    if (message.summary) payload.summary = clamp(message.summary, 400);
    if (message.sourceNote) payload.sourceNote = clamp(message.sourceNote, 200);
    await setDoc(ref, payload);
  } catch (error) {
    handleFirestoreError(error, OperationType.CREATE, path);
  }
}

export async function upsertFirestoreProject(
  uid: string,
  project: ProjectItem,
): Promise<void> {
  const id = toSafeDocId(project.id, 'proj');
  const path = `projects/${id}`;
  const ref = doc(db, 'projects', id);
  const name = clamp(project.name, 120) || 'Proyek';
  const instructions = clamp(project.instructions, 1000) || 'Sumber proyek lokal.';
  const sourceCount = Math.min(project.sources.length, 1000);
  try {
    const snap = await getDoc(ref);
    if (snap.exists()) {
      await updateDoc(ref, {
        name,
        instructions,
        sourceCount,
        updatedAt: serverTimestamp(),
      });
    } else {
      await setDoc(ref, {
        ownerUid: uid,
        name,
        instructions,
        sourceCount,
        createdAt: serverTimestamp(),
        updatedAt: serverTimestamp(),
      });
    }
  } catch (error) {
    handleFirestoreError(error, OperationType.WRITE, path);
  }
}

export async function upsertFirestoreSchedule(
  uid: string,
  schedule: ScheduleItem,
): Promise<void> {
  const id = toSafeDocId(schedule.id, 'sched');
  const path = `schedules/${id}`;
  const ref = doc(db, 'schedules', id);
  try {
    const snap = await getDoc(ref);
    if (snap.exists()) {
      const updatePayload: Record<string, unknown> = {
        active: Boolean(schedule.active),
        status: schedule.status,
        updatedAt: serverTimestamp(),
      };
      if (schedule.lastRunNote) {
        updatePayload.lastRunNote = clamp(schedule.lastRunNote, 300);
      }
      await updateDoc(ref, updatePayload);
    } else {
      const createPayload: Record<string, unknown> = {
        ownerUid: uid,
        name: clamp(schedule.name, 120) || 'Jadwal',
        command: clamp(schedule.command, 400) || 'cek health komponen',
        target: clamp(schedule.target, 80) || 'Orchestrator',
        startDate: /^\d{4}-\d{2}-\d{2}$/.test(schedule.startDate)
          ? schedule.startDate
          : '2026-01-01',
        startTime: /^\d{2}:\d{2}$/.test(schedule.startTime)
          ? schedule.startTime
          : '09:00',
        recurrence: schedule.recurrence,
        active: Boolean(schedule.active),
        status: schedule.status,
        createdAt: serverTimestamp(),
        updatedAt: serverTimestamp(),
      };
      if (schedule.lastRunNote) {
        createPayload.lastRunNote = clamp(schedule.lastRunNote, 300);
      }
      await setDoc(ref, createPayload);
    }
  } catch (error) {
    handleFirestoreError(error, OperationType.WRITE, path);
  }
}

export async function appendFirestoreAudit(
  uid: string,
  entry: Omit<AuditRecord, 'id' | 'createdAt'>,
): Promise<void> {
  const id = `audit-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
  const path = `audit/${id}`;
  try {
    const payload: Record<string, unknown> = {
      ownerUid: uid,
      kind: entry.kind,
      input: clamp(entry.input, 500) || '-',
      decision: entry.decision,
      reasonCode: clamp(entry.reasonCode, 80) || 'UNKNOWN',
      reason: clamp(entry.reason, 500) || '-',
      createdAt: serverTimestamp(),
    };
    if (entry.tier) payload.tier = entry.tier;
    await setDoc(doc(db, 'audit', id), payload);
  } catch (error) {
    handleFirestoreError(error, OperationType.CREATE, path);
  }
}

export async function listFirestoreAudit(uid: string): Promise<AuditRecord[]> {
  const path = 'audit';
  try {
    const q = query(
      collection(db, path),
      where('ownerUid', '==', uid),
      limit(FIRESTORE_PAGE_LIMIT),
    );
    const snap = await getDocs(q);
    return snap.docs
      .map((d) => {
        const data = d.data();
        return {
          id: d.id,
          kind: (data.kind as AuditRecord['kind']) || 'routing',
          input: String(data.input || ''),
          decision: (data.decision as PolicyDecision) || 'ALLOW',
          ...(data.tier ? {tier: data.tier as RouteTier} : {}),
          reasonCode: String(data.reasonCode || ''),
          reason: String(data.reason || ''),
          createdAt: toIso(data.createdAt),
        };
      })
      .sort((a, b) => b.createdAt.localeCompare(a.createdAt));
  } catch (error) {
    handleFirestoreError(error, OperationType.LIST, path);
  }
}

/**
 * Staging anti-overwrite migration from localStorage -> Cloud Firestore.
 * Uses deterministic IDs per user; skips any document that already exists.
 * Never overwrites conflicts and NEVER deletes localStorage data.
 */
export async function stageMigrateLocalDataToFirestore(
  uid: string,
  params: {
    workers: Worker[];
    tasks: WorkerTask[];
    sessions: ChatSession[];
    projects: ProjectItem[];
    schedules: ScheduleItem[];
  },
): Promise<{
  createdCount: number;
  skippedCount: number;
  workers: Worker[];
  tasks: WorkerTask[];
}> {
  let createdCount = 0;
  let skippedCount = 0;
  const uidPrefix = uid.slice(0, 8);
  const workerPrefix = `mw-${uidPrefix}`;
  const taskPrefix = `mt-${uidPrefix}`;

  // Fetch existing Firestore state once so migration NEVER double-prefixes or duplicates records
  const [existingWorkers, existingTasks] = await Promise.all([
    listFirestoreWorkers(uid),
    listFirestoreTasks(uid),
  ]);

  const existingWorkerIds = new Set(existingWorkers.map((w) => w.id));
  const workerIdByName = new Map<string, string>();
  for (const ew of existingWorkers) {
    workerIdByName.set(normalizeTaskText(ew.name), ew.id);
  }

  // Workers (bounded <= 6, deduped by deterministic ID & normalized name)
  for (const w of params.workers.slice(0, 6)) {
    const normName = normalizeTaskText(w.name);
    const id = ensurePrefixedId(workerPrefix, w.id);
    if (existingWorkerIds.has(id) || workerIdByName.has(normName)) {
      skippedCount += 1;
      continue;
    }
    const ref = doc(db, 'workers', id);
    const snap = await getDoc(ref);
    if (snap.exists()) {
      existingWorkerIds.add(id);
      workerIdByName.set(normName, id);
      skippedCount += 1;
      continue;
    }
    await setDoc(ref, {
      ownerUid: uid,
      name: clamp(w.name, 80) || 'Worker',
      role: clamp(w.role, 80) || 'Umum',
      charter: clamp(w.charter, 500) || 'Sub-chat lokal.',
      status: w.status,
      statusReason: clamp(w.statusReason, 300) || 'Siap.',
      ...(w.isProjectAgent ? {isProjectAgent: true} : {}),
      ...(w.projectId ? {projectId: toSafeDocId(w.projectId, 'proj')} : {}),
      ...(w.permission ? {permission: w.permission} : {}),
      createdAt: serverTimestamp(),
      updatedAt: serverTimestamp(),
    });
    existingWorkerIds.add(id);
    workerIdByName.set(normName, id);
    createdCount += 1;
  }

  const existingTaskIds = new Set(existingTasks.map((t) => t.id));
  const existingTaskIdemKeys = new Set(
    existingTasks.map((t) => t.idempotencyKey).filter((k): k is string => Boolean(k)),
  );
  const existingTaskFingerprints = new Set(
    existingTasks.map((t) => buildTaskFingerprint(t.workerName, t.title)),
  );

  // Tasks (bounded <= 6, deduped by ID, idempotencyKey, AND normalized workerName+title)
  for (const t of params.tasks.slice(0, 6)) {
    const id = ensurePrefixedId(taskPrefix, t.id);
    const fingerprint = buildTaskFingerprint(t.workerName, t.title);
    const alreadyExists =
      existingTaskIds.has(id) ||
      existingTaskIds.has(t.id) ||
      (t.idempotencyKey ? existingTaskIdemKeys.has(t.idempotencyKey) : false) ||
      existingTaskFingerprints.has(fingerprint);

    if (alreadyExists) {
      skippedCount += 1;
      continue;
    }

    const ref = doc(db, 'tasks', id);
    const snap = await getDoc(ref);
    if (snap.exists()) {
      existingTaskIds.add(id);
      existingTaskFingerprints.add(fingerprint);
      skippedCount += 1;
      continue;
    }

    const resolvedWorkerId =
      workerIdByName.get(normalizeTaskText(t.workerName)) ||
      ensurePrefixedId(workerPrefix, t.workerId);
    const safeStatus: TaskStatus =
      t.status === 'running' || t.status === 'cancelled' ? t.status : 'queued';
    await setDoc(ref, {
      ownerUid: uid,
      title: clamp(t.title, 240) || 'Tugas lokal',
      workerId: resolvedWorkerId,
      workerName: clamp(t.workerName, 80) || 'Produksi',
      status: safeStatus,
      reason: clamp(t.reason, 500) || 'Salinan staging dari localStorage.',
      tier: t.tier,
      decision: t.decision,
      isProductionHandoff: Boolean(t.isProductionHandoff),
      qcStatus: t.qcStatus,
      idempotencyKey: t.idempotencyKey ? clamp(t.idempotencyKey, 128) : id,
      createdAt: serverTimestamp(),
      updatedAt: serverTimestamp(),
    });
    existingTaskIds.add(id);
    if (t.idempotencyKey) existingTaskIdemKeys.add(t.idempotencyKey);
    existingTaskFingerprints.add(fingerprint);
    createdCount += 1;
  }

  // First chat session + welcome message (anti-overwrite & anti-double-prefix)
  const firstChat = params.sessions[0];
  if (firstChat) {
    const cid = ensurePrefixedId(`mc-${uidPrefix}`, firstChat.id);
    const chatRef = doc(db, 'chats', cid);
    const chatSnap = await getDoc(chatRef);
    if (!chatSnap.exists()) {
      const firstMsg = firstChat.messages[0];
      await setDoc(chatRef, {
        ownerUid: uid,
        title: clamp(firstChat.title, 120) || 'Orchestrator Utama',
        lastSnippet: firstMsg
          ? clamp(firstMsg.summary || firstMsg.content, 200)
          : 'Sesi awal',
        messageCount: firstMsg ? 1 : 0,
        createdAt: serverTimestamp(),
        updatedAt: serverTimestamp(),
      });
      createdCount += 1;
      if (firstMsg) {
        const mid = ensurePrefixedId(`mm-${uidPrefix}`, firstMsg.id);
        await setDoc(doc(db, 'chats', cid, 'messages', mid), {
          ownerUid: uid,
          role: firstMsg.role,
          content: clamp(firstMsg.content, 4000) || 'Selamat datang.',
          ...(firstMsg.summary ? {summary: clamp(firstMsg.summary, 400)} : {}),
          ...(firstMsg.sourceNote
            ? {sourceNote: clamp(firstMsg.sourceNote, 200)}
            : {}),
          createdAt: serverTimestamp(),
        });
        createdCount += 1;
      }
    } else {
      skippedCount += 1;
    }
  }

  // First project
  const firstProj = params.projects[0];
  if (firstProj) {
    const pid = ensurePrefixedId(`mp-${uidPrefix}`, firstProj.id);
    const projRef = doc(db, 'projects', pid);
    const projSnap = await getDoc(projRef);
    if (!projSnap.exists()) {
      await setDoc(projRef, {
        ownerUid: uid,
        name: clamp(firstProj.name, 120) || 'Proyek',
        instructions: clamp(firstProj.instructions, 1000) || 'Ruang proyek lokal.',
        sourceCount: Math.min(firstProj.sources.length, 1000),
        createdAt: serverTimestamp(),
        updatedAt: serverTimestamp(),
      });
      createdCount += 1;
    } else {
      skippedCount += 1;
    }
  }

  // First schedule
  const firstSched = params.schedules[0];
  if (firstSched) {
    const sid = ensurePrefixedId(`ms-${uidPrefix}`, firstSched.id);
    const schedRef = doc(db, 'schedules', sid);
    const schedSnap = await getDoc(schedRef);
    if (!schedSnap.exists()) {
      await setDoc(schedRef, {
        ownerUid: uid,
        name: clamp(firstSched.name, 120) || 'Jadwal',
        command: clamp(firstSched.command, 400) || 'cek health komponen',
        target: clamp(firstSched.target, 80) || 'Orchestrator',
        startDate: /^\d{4}-\d{2}-\d{2}$/.test(firstSched.startDate)
          ? firstSched.startDate
          : '2026-01-01',
        startTime: /^\d{2}:\d{2}$/.test(firstSched.startTime)
          ? firstSched.startTime
          : '09:00',
        recurrence: firstSched.recurrence,
        active: Boolean(firstSched.active),
        status: firstSched.status,
        ...(firstSched.lastRunNote
          ? {lastRunNote: clamp(firstSched.lastRunNote, 300)}
          : {}),
        createdAt: serverTimestamp(),
        updatedAt: serverTimestamp(),
      });
      createdCount += 1;
    } else {
      skippedCount += 1;
    }
  }

  if (createdCount > 0) {
    await appendFirestoreAudit(uid, {
      kind: 'task',
      input: `Staging migrasi lokal (${createdCount} baru, ${skippedCount} dilewati)`,
      decision: 'ALLOW',
      tier: 'T0',
      reasonCode: 'STAGING_MIGRATED',
      reason: 'Dokumen ber-ID deterministik disalin tanpa menimpa data lama dan tanpa menghapus localStorage.',
    });
  }

  const [freshWorkers, freshTasks] = await Promise.all([
    listFirestoreWorkers(uid),
    listFirestoreTasks(uid),
  ]);
  return {createdCount, skippedCount, workers: freshWorkers, tasks: freshTasks};
}
