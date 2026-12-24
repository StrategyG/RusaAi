import React, {useEffect, useMemo, useState} from 'react';
import {AlertCircle, Bot, CheckCircle2, Plus, ShieldCheck} from 'lucide-react';
import type {
  PendingPrefill,
  TaskStatus,
  Worker,
  WorkerStatus,
  WorkerTask,
} from '../types/rusa';
import {
  formatJakartaTime,
  HONEST_LABELS,
  MAX_ACTIVE_WORKERS,
} from '../lib/engine';
import {StatusChip} from './StatusChip';
import {SyncBadge} from './SyncBadge';
import {
  canTransitionTaskStatus,
  getTaskStatusLabelId,
  isTerminalTaskStatus,
  VALID_TASK_STATUSES,
} from '../lib/taskState';
import {getBackendChipLabel, type BackendDisplayMode} from '../lib/api';

interface WorkerViewProps {
  workers: Worker[];
  tasks: WorkerTask[];
  backendDisplayMode: BackendDisplayMode;
  backendStorageLabel: string;
  pendingQueueCount: number;
  onRetryTaskSync: (taskId: string) => void;
  onCreateWorker: (data: {
    name: string;
    role: string;
    charter: string;
  }) => {ok: boolean; message: string};
  onAssignTask: (data: {
    workerId: string;
    title: string;
    isProductionHandoff: boolean;
  }) => {ok: boolean; message: string};
  onTransitionTask: (
    taskId: string,
    nextStatus: TaskStatus,
    reason: string,
  ) => {ok: boolean; message: string};
  onUpdateWorkerStatus: (
    workerId: string,
    status: WorkerStatus,
    reason: string,
  ) => {ok: boolean; message: string};
  onQcReview: (data: {
    taskId: string;
    qcWorkerId: string;
    decision: 'lolos' | 'ditolak';
    evidence: string;
  }) => {ok: boolean; message: string};
  onDeleteTask: (taskId: string) => void;
  prefill: PendingPrefill | null;
  onConsumePrefill: () => void;
}

const WORKER_STATUSES: WorkerStatus[] = [
  'siap',
  'berjalan',
  'menunggu',
  'selesai',
  'terblokir',
];

export const WorkerView: React.FC<WorkerViewProps> = ({
  workers,
  tasks,
  backendDisplayMode,
  backendStorageLabel,
  pendingQueueCount,
  onRetryTaskSync,
  onCreateWorker,
  onAssignTask,
  onTransitionTask,
  onUpdateWorkerStatus,
  onQcReview,
  onDeleteTask,
  prefill,
  onConsumePrefill,
}) => {
  const [confirmDeleteTaskId, setConfirmDeleteTaskId] = useState<string | null>(null);
  const [name, setName] = useState('');
  const [role, setRole] = useState('');
  const [charter, setCharter] = useState('');

  const [selectedWorkerId, setSelectedWorkerId] = useState(
    workers[0]?.id || '',
  );
  const [taskTitle, setTaskTitle] = useState('');
  const [isProdHandoff, setIsProdHandoff] = useState(true);

  const [feedback, setFeedback] = useState<{
    type: 'ok' | 'error';
    text: string;
  } | null>(null);

  const [qcDraft, setQcDraft] = useState<
    Record<string, {qcWorkerId: string; evidence: string}>
  >({});

  useEffect(() => {
    if (!workers.some((w) => w.id === selectedWorkerId) && workers[0]) {
      setSelectedWorkerId(workers[0].id);
    }
  }, [workers, selectedWorkerId]);

  useEffect(() => {
    if (prefill && prefill.target === 'worker') {
      if (prefill.workerName) setName(prefill.workerName);
      if (prefill.workerRole) setRole(prefill.workerRole);
      if (prefill.text) setCharter(prefill.text);
      setFeedback({
        type: 'ok',
        text: 'Form worker diisi dari template. Belum dibuat sampai Anda menekan Buat worker.',
      });
      onConsumePrefill();
    }
  }, [prefill, onConsumePrefill]);

  const activeWorkerCount = useMemo(
    () => workers.filter((w) => w.status === 'berjalan').length,
    [workers],
  );

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    const res = onCreateWorker({name, role, charter});
    setFeedback({type: res.ok ? 'ok' : 'error', text: res.message});
    if (res.ok) {
      setName('');
      setRole('');
      setCharter('');
    }
  };

  const handleAssign = (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedWorkerId || !taskTitle.trim()) {
      setFeedback({
        type: 'error',
        text: 'Pilih worker dan isi deskripsi tugas terlebih dahulu.',
      });
      return;
    }
    const res = onAssignTask({
      workerId: selectedWorkerId,
      title: taskTitle.trim(),
      isProductionHandoff: isProdHandoff,
    });
    setFeedback({type: res.ok ? 'ok' : 'error', text: res.message});
    if (res.ok) setTaskTitle('');
  };

  return (
    <div className="h-full overflow-y-auto bg-rusa-bg px-4 md:px-6 py-6">
      <div className="mx-auto max-w-[960px] space-y-6">
        <header className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h1 className="text-[20px] font-semibold leading-[1.3] text-white">
              Worker & Handoff
            </h1>
            <StatusChip
              label={`WIP ${activeWorkerCount}/${MAX_ACTIVE_WORKERS}`}
              tone={activeWorkerCount > 0 ? 'accent' : 'default'}
              dot
            />
          </div>
          <p className="max-w-[68ch] text-[15px] leading-[1.6] text-rusa-text-2">
            {HONEST_LABELS.workerNote}. {HONEST_LABELS.qcNote}.
          </p>
          <div className="rounded-[12px] border border-rusa-line bg-rusa-surface-3 px-4 py-2.5 text-[12px] leading-[1.55] text-rusa-text-2 break-words">
            <span className="font-medium text-white">
              {getBackendChipLabel(backendDisplayMode)}
            </span>
            {' — '}
            {backendDisplayMode === 'permanent'
              ? 'Terverifikasi probe tulis-baca Cloud Firestore (asia-southeast2 Jakarta, paket Spark).'
              : backendDisplayMode === 'syncing'
                ? 'Sedang menyinkronkan perubahan ke Cloud Firestore...'
                : backendDisplayMode === 'preview'
                  ? `${backendStorageLabel}. Mode lokal aktif. Data hanya di perangkat ini (sementara).`
                  : 'Offline — tersimpan lokal (fallback). Mode lokal aktif. Data hanya di perangkat ini (sementara).'}
            {pendingQueueCount > 0 ? ` · ${pendingQueueCount} antrean menunggu online.` : ''}
          </div>
        </header>

        {feedback && (
          <div
            role="status"
            className="flex items-start gap-2 rounded-[12px] border border-rusa-line bg-rusa-surface-2 px-4 py-3 text-[13.5px] text-white"
          >
            {feedback.type === 'ok' ? (
              <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-rusa-accent" strokeWidth={1.75} />
            ) : (
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rusa-accent" strokeWidth={1.75} />
            )}
            <span>{feedback.text}</span>
          </div>
        )}

        {/* Two clean equal-height forms */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2 items-stretch">
          <form
            onSubmit={handleCreate}
            className="flex flex-col justify-between rounded-[16px] border border-rusa-line bg-rusa-surface p-5 space-y-4"
          >
            <div className="space-y-4">
              <h2 className="text-[15px] font-semibold text-white">
                Buat worker baru
              </h2>
              <div className="space-y-2">
                <label
                  htmlFor="worker-name"
                  className="block text-[13.5px] font-semibold text-white"
                >
                  Nama worker
                </label>
                <input
                  id="worker-name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Mis. Dokumentasi"
                  className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[15px] text-white placeholder:text-rusa-text-2"
                />
              </div>
              <div className="space-y-2">
                <label
                  htmlFor="worker-role"
                  className="block text-[13.5px] font-semibold text-white"
                >
                  Peran
                </label>
                <input
                  id="worker-role"
                  value={role}
                  onChange={(e) => setRole(e.target.value)}
                  placeholder="Mis. Penulis Teknis / QC"
                  className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[15px] text-white placeholder:text-rusa-text-2"
                />
              </div>
              <div className="space-y-2">
                <label
                  htmlFor="worker-charter"
                  className="block text-[13.5px] font-semibold text-white"
                >
                  Charter singkat
                </label>
                <textarea
                  id="worker-charter"
                  value={charter}
                  onChange={(e) => setCharter(e.target.value)}
                  rows={2}
                  placeholder="Batasan dan tanggung jawab utama worker..."
                  className="w-full rounded-[12px] border border-rusa-line bg-rusa-bg p-3 text-[15px] leading-[1.55] text-white placeholder:text-rusa-text-2"
                />
              </div>
            </div>
            <button
              type="submit"
              className="inline-flex h-11 items-center justify-center gap-2 rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
            >
              <Plus className="h-5 w-5" strokeWidth={1.75} />
              Buat worker
            </button>
          </form>

          <form
            onSubmit={handleAssign}
            className="flex flex-col justify-between rounded-[16px] border border-rusa-line bg-rusa-surface p-5 space-y-4"
          >
            <div className="space-y-4">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-[15px] font-semibold text-white">
                  Tugaskan ke worker
                </h2>
                <StatusChip label={`Maks ${MAX_ACTIVE_WORKERS} aktif`} />
              </div>
              <div className="space-y-2">
                <label
                  htmlFor="assign-worker"
                  className="block text-[13.5px] font-semibold text-white"
                >
                  Pilih worker
                </label>
                <select
                  id="assign-worker"
                  value={selectedWorkerId}
                  onChange={(e) => setSelectedWorkerId(e.target.value)}
                  className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[13.5px] text-white"
                >
                  {workers.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.name} ({w.status})
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-2">
                <label
                  htmlFor="assign-task"
                  className="block text-[13.5px] font-semibold text-white"
                >
                  Deskripsi tugas
                </label>
                <textarea
                  id="assign-task"
                  value={taskTitle}
                  onChange={(e) => setTaskTitle(e.target.value)}
                  rows={2}
                  placeholder="Mis. cek health komponen dan susun bukti"
                  className="w-full rounded-[12px] border border-rusa-line bg-rusa-bg p-3 text-[15px] leading-[1.55] text-white placeholder:text-rusa-text-2"
                />
              </div>
              <label className="flex min-h-[44px] cursor-pointer items-center gap-3 text-[13.5px] text-rusa-text-2">
                <input
                  type="checkbox"
                  checked={isProdHandoff}
                  onChange={(e) => setIsProdHandoff(e.target.checked)}
                  className="h-4 w-4 accent-[#7db4ff]"
                />
                <span>Handoff produksi (wajib QC terpisah + bukti)</span>
              </label>
            </div>
            <button
              type="submit"
              className="h-11 rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
            >
              Buat & tugaskan
            </button>
          </form>
        </div>

        {/* Hairline-divided Worker list */}
        <section className="space-y-3">
          <h2 className="text-[15px] font-semibold text-white">
            Daftar Worker ({workers.length})
          </h2>
          <div className="divide-y divide-rusa-line border-t border-b border-rusa-line">
            {workers.map((worker) => (
              <div key={worker.id} className="py-3 space-y-3">
                <div className="flex min-h-[56px] items-center gap-3">
                  <span
                    aria-hidden="true"
                    className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[12px] bg-rusa-surface text-rusa-accent"
                  >
                    <Bot className="h-5 w-5" strokeWidth={1.75} />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="truncate text-[15px] font-semibold text-white">
                        {worker.name}
                      </h3>
                      <span className="truncate text-[12px] text-rusa-text-2">
                        {worker.role}
                        {worker.isProjectAgent
                          ? ` · ${worker.permission || 'Baca saja'}`
                          : ''}
                      </span>
                    </div>
                    <p className="truncate text-[13.5px] text-rusa-text-2">
                      {worker.statusReason}
                    </p>
                  </div>
                  <StatusChip
                    label={worker.status}
                    tone={worker.status === 'berjalan' ? 'accent' : 'default'}
                    dot
                  />
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 pl-0 sm:pl-12">
                  <p className="text-[12px] text-rusa-text-2 max-w-[54ch]">
                    {worker.charter}
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {WORKER_STATUSES.map((st) => (
                      <button
                        key={st}
                        type="button"
                        onClick={() => {
                          const res = onUpdateWorkerStatus(
                            worker.id,
                            st,
                            `Diubah manual ke ${st} dari layar Worker.`,
                          );
                          setFeedback({
                            type: res.ok ? 'ok' : 'error',
                            text: res.message,
                          });
                        }}
                        className={`h-11 rounded-[12px] border px-3 text-[12px] rusa-press rusa-transition ${
                          worker.status === st
                            ? 'border-rusa-accent bg-rusa-surface-2 text-white'
                            : 'border-rusa-line bg-rusa-bg text-rusa-text-2 hover:bg-rusa-surface hover:text-white'
                        }`}
                      >
                        {st}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Hairline-divided Tasks & Independent QC Gate */}
        <section className="space-y-3">
          <h2 className="text-[15px] font-semibold text-white">
            Antrean Tugas & Gerbang QC ({tasks.length})
          </h2>
          {tasks.length === 0 ? (
            <div className="flex flex-col items-start gap-3 border-t border-rusa-line pt-4">
              <p className="text-[13.5px] leading-[1.6] text-rusa-text-2">
                Belum ada tugas worker yang tercatat di sesi lokal ini.
              </p>
              <button
                type="button"
                onClick={() => document.getElementById('assign-task')?.focus()}
                className="h-12 md:h-11 rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
              >
                Buat tugas pertama
              </button>
            </div>
          ) : (
            <div className="divide-y divide-rusa-line border-t border-b border-rusa-line">
              {tasks.map((task) => {
                const draft = qcDraft[task.id] || {
                  qcWorkerId:
                    workers.find((w) => w.id !== task.workerId)?.id || '',
                  evidence: '',
                };
                const isSelfReviewer = draft.qcWorkerId === task.workerId;

                return (
                  <article key={task.id} className="py-4 space-y-3">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="min-w-0 flex-1 space-y-1">
                        <h3 className="text-[15px] font-semibold text-white">
                          {task.title}
                        </h3>
                        <div className="text-[12px] text-rusa-text-2 tabular-nums">
                          Produsen: {task.workerName} · {task.status} ·{' '}
                          {formatJakartaTime(task.updatedAt)}
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <StatusChip
                          label={`${task.tier} ${task.decision}`}
                          tone={task.decision === 'ALLOW' ? 'accent' : 'default'}
                        />
                        {task.isProductionHandoff && (
                          <StatusChip
                            label={`QC: ${task.qcStatus}`}
                            tone={task.qcStatus === 'lolos' ? 'accent' : 'default'}
                          />
                        )}
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <SyncBadge
                        state={task.syncState}
                        errorText={task.syncError}
                        onRetry={() => onRetryTaskSync(task.id)}
                      />
                      {isTerminalTaskStatus(task.status) && (
                        <span className="text-[12px] text-rusa-text-2">
                          Status final ({getTaskStatusLabelId(task.status)})
                        </span>
                      )}
                    </div>

                    <p className="text-[13.5px] text-rusa-text-2 break-words">{task.reason}</p>

                    <div className="flex flex-wrap gap-2">
                      {VALID_TASK_STATUSES.map((st) => {
                        const isCurrent = task.status === st;
                        const allowed = canTransitionTaskStatus(task.status, st);
                        return (
                          <button
                            key={st}
                            type="button"
                            disabled={!allowed && !isCurrent}
                            onClick={() => {
                              const res = onTransitionTask(
                                task.id,
                                st,
                                `Transisi ke ${st} (${getTaskStatusLabelId(st)}).`,
                              );
                              setFeedback({
                                type: res.ok ? 'ok' : 'error',
                                text: res.message,
                              });
                            }}
                            title={
                              allowed || isCurrent
                                ? `Ubah status ke ${st}`
                                : `Transisi ${task.status} → ${st} tidak diizinkan`
                            }
                            className={`min-h-[48px] md:min-h-[44px] rounded-[12px] border px-3 text-[12px] rusa-press rusa-transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rusa-accent ${
                              isCurrent
                                ? 'border-rusa-accent bg-rusa-surface-2 text-white'
                                : allowed
                                  ? 'border-rusa-line bg-rusa-bg text-rusa-text-2 hover:bg-rusa-surface hover:text-white'
                                  : 'border-rusa-line bg-rusa-bg text-rusa-text-2 opacity-40 cursor-not-allowed'
                            }`}
                          >
                            {st}
                          </button>
                        );
                      })}
                      {confirmDeleteTaskId === task.id ? (
                        <div className="flex items-center gap-2 ml-auto">
                          <button
                            type="button"
                            onClick={() => {
                              onDeleteTask(task.id);
                              setConfirmDeleteTaskId(null);
                            }}
                            className="min-h-[48px] md:min-h-[44px] rounded-[12px] bg-white px-3 text-[12px] font-semibold text-black hover:opacity-90 rusa-press focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rusa-accent"
                          >
                            Ya, arsipkan
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmDeleteTaskId(null)}
                            className="min-h-[48px] md:min-h-[44px] rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[12px] text-rusa-text-2 hover:text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rusa-accent"
                          >
                            Batal
                          </button>
                        </div>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteTaskId(task.id)}
                          className="ml-auto min-h-[48px] md:min-h-[44px] rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[12px] text-rusa-text-2 hover:bg-rusa-surface hover:text-white rusa-press rusa-transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rusa-accent"
                        >
                          Hapus (arsip)
                        </button>
                      )}
                    </div>

                    {task.isProductionHandoff && (
                      <div className="rounded-[12px] bg-rusa-surface-3 p-4 space-y-3">
                        <div className="flex items-center gap-2 text-[13.5px] font-semibold text-white">
                          <ShieldCheck
                            className="h-5 w-5 text-rusa-accent"
                            strokeWidth={1.75}
                          />
                          Gerbang QC Independen
                        </div>
                        {task.qcStatus === 'lolos' ? (
                          <p className="text-[13.5px] text-rusa-text-2">
                            Lolos oleh <span className="text-white">{task.qcWorkerName}</span> · Bukti: {task.qcEvidence}
                          </p>
                        ) : (
                          <div className="space-y-3">
                            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                              <div className="space-y-2">
                                <label
                                  htmlFor={`qc-worker-${task.id}`}
                                  className="block text-[13.5px] font-semibold text-white"
                                >
                                  Worker QC terpisah
                                </label>
                                <select
                                  id={`qc-worker-${task.id}`}
                                  value={draft.qcWorkerId}
                                  onChange={(e) =>
                                    setQcDraft((prev) => ({
                                      ...prev,
                                      [task.id]: {
                                        ...draft,
                                        qcWorkerId: e.target.value,
                                      },
                                    }))
                                  }
                                  className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[13.5px] text-white"
                                >
                                  {workers.map((w) => (
                                    <option key={w.id} value={w.id}>
                                      {w.name}
                                      {w.id === task.workerId ? ' (Produsen)' : ''}
                                    </option>
                                  ))}
                                </select>
                              </div>
                              <div className="space-y-2">
                                <label
                                  htmlFor={`qc-evidence-${task.id}`}
                                  className="block text-[13.5px] font-semibold text-white"
                                >
                                  Bukti pemeriksaan QC
                                </label>
                                <input
                                  id={`qc-evidence-${task.id}`}
                                  value={draft.evidence}
                                  onChange={(e) =>
                                    setQcDraft((prev) => ({
                                      ...prev,
                                      [task.id]: {
                                        ...draft,
                                        evidence: e.target.value,
                                      },
                                    }))
                                  }
                                  placeholder="Mis. Log cek health T0"
                                  className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[13.5px] text-white placeholder:text-rusa-text-2"
                                />
                              </div>
                            </div>
                            {isSelfReviewer && (
                              <p className="text-[12px] text-rusa-accent">
                                Produsen ({task.workerName}) tidak dapat meloloskan hasil sendiri. Pilih worker QC lain.
                              </p>
                            )}
                            <div className="flex flex-wrap gap-2">
                              <button
                                type="button"
                                onClick={() => {
                                  const res = onQcReview({
                                    taskId: task.id,
                                    qcWorkerId: draft.qcWorkerId,
                                    decision: 'lolos',
                                    evidence: draft.evidence,
                                  });
                                  setFeedback({
                                    type: res.ok ? 'ok' : 'error',
                                    text: res.message,
                                  });
                                }}
                                className="h-11 rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
                              >
                                Loloskan QC
                              </button>
                              <button
                                type="button"
                                onClick={() => {
                                  const res = onQcReview({
                                    taskId: task.id,
                                    qcWorkerId: draft.qcWorkerId,
                                    decision: 'ditolak',
                                    evidence: draft.evidence,
                                  });
                                  setFeedback({
                                    type: res.ok ? 'ok' : 'error',
                                    text: res.message,
                                  });
                                }}
                                className="h-11 rounded-[12px] border border-rusa-line bg-rusa-bg px-4 text-[13.5px] font-medium text-white hover:bg-rusa-surface-2 rusa-press rusa-transition"
                              >
                                Tolak handoff
                              </button>
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </article>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </div>
  );
};
