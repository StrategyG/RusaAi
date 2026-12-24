import React, {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import {
  BookOpen,
  Bot,
  Home,
  LayoutGrid,
  Menu as MenuIcon,
  PanelRight,
  Undo2,
} from 'lucide-react';
import type {
  AttachmentMeta,
  ChatMessage,
  ChatSession,
  DensitySetting,
  FlowMode,
  HealthStatusItem,
  MentionItem,
  MotionSetting,
  NavView,
  PanelDefaultSetting,
  PendingPrefill,
  ReasoningModeId,
  RightPanelTab,
  RusaAppState,
  ScheduleItem,
  TaskStatus,
  TemplateItem,
  TextSizeSetting,
  WorkerStatus,
} from './types/rusa';
import {loadAppState, makeId, saveAppState} from './lib/storage';
import {
  buildLocalAssistantReply,
  computeNextRun,
  HONEST_LABELS,
  isProductionTask,
  MAX_ACTIVE_WORKERS,
  parseAssignCommand,
  queryProjectSources,
  routeTask,
} from './lib/engine';
import {onAuthStateChanged} from 'firebase/auth';
import {
  createBackendTask,
  deleteBackendTask,
  fetchBackendHealth,
  fetchBackendMcpStatus,
  fetchBackendModeFlowStatus,
  fetchBackendTasks,
  fetchBackendWorkers,
  patchBackendTask,
  resolveBackendDisplayMode,
  type AuthUiState,
  type BackendConnectionState,
  type FirestoreSyncState,
} from './lib/api';
import {
  auth,
  consumeGoogleRedirectResult,
  formatHumanAuthError,
  isQuotaExhaustedError,
  runFirestorePersistenceProbe,
  signInWithGoogle,
  signOutFirebase,
} from './lib/firebase';
import {
  appendFirestoreAudit,
  appendFirestoreChatMessage,
  createFirestoreTask,
  createFirestoreWorker,
  softDeleteFirestoreTask,
  stageMigrateLocalDataToFirestore,
  updateFirestoreTask,
  updateFirestoreWorkerStatus,
  upsertFirestoreChat,
  upsertFirestoreProject,
  upsertFirestoreSchedule,
} from './lib/firestoreStore';
import {
  dequeueOfflineJob,
  enqueueOfflineJob,
  loadOfflineQueue,
  type OfflineSyncJob,
} from './lib/offlineQueue';
import {
  buildTaskFingerprint,
  buildTaskPayloadIdempotencyKey,
  canTransitionTaskStatus,
  getAllowedNextStatuses,
  isTerminalTaskStatus,
} from './lib/taskState';
import {Sidebar} from './components/Sidebar';
import {RightPanel} from './components/RightPanel';
import {CommandPalette} from './components/CommandPalette';
import {ChatView} from './components/ChatView';
import {WorkerView} from './components/WorkerView';
import {DashboardView} from './components/DashboardView';
import {McpView} from './components/McpView';
import {SkillView} from './components/SkillView';
import {ModeFlowView} from './components/ModeFlowView';
import {TemplateView} from './components/TemplateView';
import {ProjectView} from './components/ProjectView';
import {ScheduleView} from './components/ScheduleView';
import {MenuView} from './components/MenuView';

const VIEW_TITLES: Record<NavView, string> = {
  chat: 'Chat',
  worker: 'Worker',
  dashboard: 'Dashboard',
  mcp: 'Plugin MCP',
  skill: 'Skill',
  'mode-flow': 'Mode Flow',
  template: 'Template',
  proyek: 'Proyek',
  terjadwal: 'Terjadwal',
  menu: 'Menu',
};

interface ToastState {
  message: string;
  undoLabel?: string;
  onUndo?: () => void;
}

export default function App() {
  const initialStateRef = useRef<RusaAppState | null>(null);
  if (initialStateRef.current === null) {
    initialStateRef.current = loadAppState();
  }
  const [state, setState] = useState<RusaAppState>(() => initialStateRef.current!);
  const [activeView, setActiveView] = useState<NavView>('chat');
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  // Panel kerja CLOSED by default; respects saved preference in localStorage
  const [rightPanelOpen, setRightPanelOpen] = useState<boolean>(
    () => initialStateRef.current!.settings.panelDefaultOpen === 'open',
  );
  const [rightPanelTab, setRightPanelTab] = useState<RightPanelTab>('tugas');
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [prefill, setPrefill] = useState<PendingPrefill | null>(null);
  const [toast, setToast] = useState<ToastState | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [draftSavedAt, setDraftSavedAt] = useState<string | null>(null);
  const [backendStatus, setBackendStatus] = useState<BackendConnectionState>('checking');
  const [backendStorageLabel, setBackendStorageLabel] = useState<string>(
    'Mode lokal (backend tidak terhubung)',
  );
  const [firestoreStatus, setFirestoreStatus] = useState<FirestoreSyncState>('signed-out');
  const [authUiState, setAuthUiState] = useState<AuthUiState>('signed-out');
  // Sesi Authenticator (TOTP 1 pengguna): mode lokal jujur, bukan Firestore.
  const [totpAuthenticated, setTotpAuthenticated] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const [userUid, setUserUid] = useState<string | null>(null);
  const [userDisplayName, setUserDisplayName] = useState<string | null>(null);
  const [userEmail, setUserEmail] = useState<string | null>(null);
  const [isOnline, setIsOnline] = useState<boolean>(() =>
    typeof navigator !== 'undefined' ? navigator.onLine : true,
  );
  const [probeInfo, setProbeInfo] = useState<{
    verified: boolean;
    latencyMs?: number;
    errorMessage?: string;
    checkedAt?: string;
  } | null>(null);
  const [quotaExhausted, setQuotaExhausted] = useState(false);
  const [offlineQueue, setOfflineQueue] = useState<OfflineSyncJob[]>(() =>
    loadOfflineQueue(),
  );
  const [activeSyncCount, setActiveSyncCount] = useState(0);

  const stateRef = useRef<RusaAppState>(state);
  stateRef.current = state;
  const firestoreStatusRef = useRef<FirestoreSyncState>(firestoreStatus);
  firestoreStatusRef.current = firestoreStatus;
  const userUidRef = useRef<string | null>(userUid);
  userUidRef.current = userUid;
  const probeVerifiedRef = useRef<boolean>(false);
  probeVerifiedRef.current = Boolean(probeInfo?.verified);
  const queueRef = useRef<OfflineSyncJob[]>(offlineQueue);
  queueRef.current = offlineQueue;
  const flushingQueueRef = useRef<boolean>(false);

  const toastTimerRef = useRef<number | null>(null);
  const processingTimerRef = useRef<number | null>(null);
  const panelToggleBtnRef = useRef<HTMLButtonElement | null>(null);
  const mobileMenuBtnRef = useRef<HTMLButtonElement | null>(null);
  const lastFocusRef = useRef<HTMLElement | null>(null);

  const showToast = useCallback(
    (
      message: string,
      options?: {durationMs?: number; undoLabel?: string; onUndo?: () => void},
    ) => {
      setToast({
        message,
        undoLabel: options?.undoLabel,
        onUndo: options?.onUndo,
      });
      if (toastTimerRef.current) {
        window.clearTimeout(toastTimerRef.current);
      }
      toastTimerRef.current = window.setTimeout(
        () => {
          setToast(null);
        },
        options?.durationMs ?? 3200,
      );
    },
    [],
  );

  // Persist state locally
  useEffect(() => {
    saveAppState(state);
  }, [state]);

  // Apply comfort settings on <html> immediately without reload
  useEffect(() => {
    document.documentElement.setAttribute('data-density', state.settings.density);
    document.documentElement.setAttribute('data-motion', state.settings.motion);
    document.documentElement.setAttribute('data-text-size', state.settings.textSize);
  }, [state.settings.density, state.settings.motion, state.settings.textSize]);

  useEffect(() => {
    return () => {
      if (toastTimerRef.current) window.clearTimeout(toastTimerRef.current);
      if (processingTimerRef.current) window.clearTimeout(processingTimerRef.current);
    };
  }, []);

  const setTaskSyncState = useCallback(
    (taskId: string, syncState: 'saved' | 'syncing' | 'pending' | 'failed' | 'local', syncError?: string) => {
      setState((prev) => ({
        ...prev,
        tasks: prev.tasks.map((t) =>
          t.id === taskId ? {...t, syncState, syncError} : t,
        ),
      }));
    },
    [],
  );

  const setMessageSyncState = useCallback(
    (
      sessionId: string,
      messageId: string,
      syncState: 'saved' | 'syncing' | 'pending' | 'failed' | 'local',
      syncError?: string,
    ) => {
      setState((prev) => ({
        ...prev,
        sessions: prev.sessions.map((s) =>
          s.id !== sessionId
            ? s
            : {
                ...s,
                messages: s.messages.map((m) =>
                  m.id === messageId ? {...m, syncState, syncError} : m,
                ),
              },
        ),
      }));
    },
    [],
  );

  const pushOfflineJob = useCallback((job: OfflineSyncJob) => {
    setOfflineQueue((prev) => enqueueOfflineJob(prev, job));
  }, []);

  const markSyncStarted = useCallback(() => {
    setActiveSyncCount((c) => c + 1);
  }, []);

  const markSyncFinished = useCallback(() => {
    setActiveSyncCount((c) => Math.max(0, c - 1));
  }, []);

  // Stuck-sync watchdog: fails any item stuck in 'syncing' longer than 12s
  const syncWatchdogTimers = useRef<Map<string, number>>(new Map());
  const startItemWatchdog = useCallback(
    (key: string, onTimeout: () => void) => {
      const existing = syncWatchdogTimers.current.get(key);
      if (existing) window.clearTimeout(existing);
      const timer = window.setTimeout(() => {
        syncWatchdogTimers.current.delete(key);
        onTimeout();
      }, 12_000);
      syncWatchdogTimers.current.set(key, timer);
    },
    [],
  );
  const clearItemWatchdog = useCallback((key: string) => {
    const existing = syncWatchdogTimers.current.get(key);
    if (existing) {
      window.clearTimeout(existing);
      syncWatchdogTimers.current.delete(key);
    }
  }, []);

  useEffect(() => {
    return () => {
      for (const timer of syncWatchdogTimers.current.values()) {
        window.clearTimeout(timer);
      }
      syncWatchdogTimers.current.clear();
    };
  }, []);

  // Online / offline listeners
  useEffect(() => {
    const handleOnline = () => setIsOnline(true);
    const handleOffline = () => setIsOnline(false);
    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);
    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
    };
  }, []);

  const runFirestoreSync = useCallback(
    (action: (uid: string) => Promise<void>, opts?: {onFail?: (msg: string) => void}) => {
      const uid = userUidRef.current;
      if (!uid || !probeVerifiedRef.current || !navigator.onLine) return;
      markSyncStarted();
      void action(uid)
        .catch((err) => {
          const isQuota = isQuotaExhaustedError(err);
          if (isQuota) {
            setQuotaExhausted(true);
            const msg = 'Kuota gratis Firestore habis. Data tetap aman di lokal.';
            opts?.onFail?.(msg);
            showToast(msg);
            return;
          }
          const rawMsg = err instanceof Error ? err.message : String(err);
          const lower = rawMsg.toLowerCase();
          const isPermissionOrAuth =
            lower.includes('permission') ||
            lower.includes('insufficient') ||
            lower.includes('unauthenticated');
          if (isPermissionOrAuth) {
            setFirestoreStatus('error');
            probeVerifiedRef.current = false;
            setProbeInfo((prev) => ({
              verified: false,
              latencyMs: prev?.latencyMs,
              errorMessage:
                'Akses Firestore ditolak — pastikan masuk dengan akun Google terverifikasi.',
              checkedAt: new Date().toISOString(),
            }));
          }
          const msg = isPermissionOrAuth
            ? 'Izin Firestore ditolak — data aman di lokal.'
            : 'Sinkronisasi gagal — data aman di lokal.';
          opts?.onFail?.(msg);
          showToast(
            isPermissionOrAuth
              ? 'Sinkronisasi Firestore gagal (izin) — memakai fallback lokal.'
              : 'Sinkronisasi Firestore gagal — memakai fallback lokal.',
          );
        })
        .finally(() => markSyncFinished());
    },
    [showToast, markSyncStarted, markSyncFinished],
  );

  // Flush persistent offline queue sequentially without duplicates once online & probe-verified
  const flushOfflineQueue = useCallback(async () => {
    const uid = userUidRef.current;
    if (
      !uid ||
      !probeVerifiedRef.current ||
      !navigator.onLine ||
      flushingQueueRef.current
    ) {
      return;
    }
    const jobs = [...queueRef.current];
    if (jobs.length === 0) return;

    flushingQueueRef.current = true;
    markSyncStarted();
    try {
      for (const job of jobs) {
        if (!navigator.onLine) break;
        try {
          if (job.kind === 'task_create') {
            setTaskSyncState(job.itemId, 'syncing');
            await createFirestoreTask(uid, job.task);
            setTaskSyncState(job.itemId, 'saved');
          } else if (job.kind === 'task_transition') {
            setTaskSyncState(job.itemId, 'syncing');
            await updateFirestoreTask(job.itemId, {
              status: job.status,
              reason: job.reason,
            });
            setTaskSyncState(job.itemId, 'saved');
          } else if (job.kind === 'task_soft_delete') {
            await softDeleteFirestoreTask(job.itemId);
          } else if (job.kind === 'chat_message') {
            setMessageSyncState(job.session.id, job.message.id, 'syncing');
            await upsertFirestoreChat(uid, job.session);
            await appendFirestoreChatMessage(uid, job.session.id, job.message);
            setMessageSyncState(job.session.id, job.message.id, 'saved');
          }
          setOfflineQueue((prev) => dequeueOfflineJob(prev, job.idempotencyKey));
        } catch (err) {
          if (isQuotaExhaustedError(err)) {
            setQuotaExhausted(true);
            showToast('Kuota gratis Firestore habis. Antrean tetap tersimpan lokal.');
            break;
          }
          if (job.kind === 'task_create' || job.kind === 'task_transition') {
            setTaskSyncState(job.itemId, 'failed', 'Gagal sinkronisasi');
          } else if (job.kind === 'chat_message') {
            setMessageSyncState(job.session.id, job.message.id, 'failed', 'Gagal sinkronisasi');
          }
        }
      }
    } finally {
      flushingQueueRef.current = false;
      markSyncFinished();
    }
  }, [markSyncStarted, markSyncFinished, setTaskSyncState, setMessageSyncState, showToast]);

  useEffect(() => {
    if (isOnline && probeInfo?.verified && offlineQueue.length > 0) {
      void flushOfflineQueue();
    }
  }, [isOnline, probeInfo?.verified, offlineQueue.length, flushOfflineQueue]);

  // Execute live write-read permanence probe + deterministic staging migration
  const verifyProbeAndStageMigrate = useCallback(
    async (uid: string) => {
      setFirestoreStatus('connecting');
      const probe = await runFirestorePersistenceProbe(uid);
      setProbeInfo({
        verified: probe.verified,
        latencyMs: probe.latencyMs,
        errorMessage: probe.errorMessage,
        checkedAt: new Date().toISOString(),
      });
      if (probe.quotaExhausted) {
        setQuotaExhausted(true);
      }
      if (!probe.verified) {
        setFirestoreStatus('error');
        showToast(
          probe.errorMessage ||
            'Probe Firestore gagal — memakai penyimpanan lokal sementara.',
        );
        return;
      }

      setQuotaExhausted(false);
      setFirestoreStatus('connected');
      probeVerifiedRef.current = true;

      try {
        const snap = stateRef.current;
        const result = await stageMigrateLocalDataToFirestore(uid, {
          workers: snap.workers,
          tasks: snap.tasks,
          sessions: snap.sessions,
          projects: snap.projects,
          schedules: snap.schedules,
        });
        setState((prev) => ({
          ...prev,
          workers:
            result.workers.length > 0
              ? [
                  ...result.workers,
                  ...prev.workers.filter(
                    (w) =>
                      w.isProjectAgent &&
                      !result.workers.some((fw) => fw.id === w.id),
                  ),
                ]
              : prev.workers,
          tasks: result.tasks.length > 0 ? result.tasks : prev.tasks,
        }));
        showToast(
          result.createdCount > 0
            ? `Backend SIAP — Firestore permanen (${result.createdCount} data baru disalin, ${result.skippedCount} dilewati).`
            : 'Backend SIAP — Firestore permanen terverifikasi.',
        );
        void flushOfflineQueue();
      } catch (err) {
        if (isQuotaExhaustedError(err)) {
          setQuotaExhausted(true);
        }
        showToast('Probe lulus, tetapi staging migrasi tertunda — data lokal tetap aman.');
      }
    },
    [showToast, flushOfflineQueue],
  );

  // Handle Google redirect fallback result + optional auth listener
  useEffect(() => {
    void consumeGoogleRedirectResult().then((res) => {
      if (res.errorMessage) {
        setAuthUiState('error');
        setAuthError(res.errorMessage);
      }
    });

    const unsub = onAuthStateChanged(auth, (user) => {
      if (!user) {
        setUserUid(null);
        setUserDisplayName(null);
        setUserEmail(null);
        setProbeInfo(null);
        probeVerifiedRef.current = false;
        setFirestoreStatus('signed-out');
        setAuthUiState((prev) => (prev === 'error' ? prev : 'signed-out'));
        return;
      }
      setUserUid(user.uid);
      setUserDisplayName(user.displayName || null);
      setUserEmail(user.email || 'Akun Google');
      setAuthError(null);
      setAuthUiState('signed-in');
      void verifyProbeAndStageMigrate(user.uid);
    });
    return () => unsub();
  }, [verifyProbeAndStageMigrate]);

  const handleSignInGoogle = useCallback(async () => {
    setAuthError(null);
    setAuthUiState('signing-in');
    try {
      const res = await signInWithGoogle();
      if (res.redirected) {
        showToast('Popup diblokir — mengalihkan ke halaman masuk Google…');
      }
    } catch (err) {
      const msg = formatHumanAuthError(err);
      setAuthUiState('error');
      setAuthError(msg);
      showToast(msg);
    }
  }, [showToast]);

  const handleSignOutGoogle = useCallback(async () => {
    try {
      await signOutFirebase();
      setFirestoreStatus('signed-out');
      setAuthUiState('signed-out');
      setAuthError(null);
      setUserUid(null);
      setUserDisplayName(null);
      setUserEmail(null);
      setProbeInfo(null);
      probeVerifiedRef.current = false;
      showToast('Keluar dari Google — Mode lokal aktif. Data hanya di perangkat ini (sementara).');
    } catch {
      showToast('Gagal keluar dari Google.');
    }
  }, [showToast]);

  const handleRunProbe = useCallback(() => {
    const uid = userUidRef.current;
    if (!uid) {
      showToast('Masuk Google terlebih dahulu untuk menjalankan probe permanen.');
      return;
    }
    void verifyProbeAndStageMigrate(uid);
  }, [verifyProbeAndStageMigrate, showToast]);

  const handleLogAudit = useCallback(
    (entry: {
      kind: 'routing' | 'policy';
      input: string;
      decision: 'ALLOW' | 'DENY';
      tier?: 'T0' | 'T1' | 'T2' | 'T3' | 'T4';
      reasonCode: string;
      reason: string;
    }) => {
      runFirestoreSync((uid) => appendFirestoreAudit(uid, entry));
    },
    [runFirestoreSync],
  );

  const refreshBackend = useCallback(async (announce = false) => {
    setBackendStatus('checking');
    const [healthRes, tasksRes, workersRes] = await Promise.all([
      fetchBackendHealth(),
      fetchBackendTasks(),
      fetchBackendWorkers(),
    ]);

    if (!healthRes.reachable || !healthRes.ok || !healthRes.data) {
      setBackendStatus('offline');
      setBackendStorageLabel('Mode lokal (backend tidak terhubung)');
      if (announce) {
        showToast('Mode lokal (backend tidak terhubung) — memakai localStorage.');
      }
      return;
    }

    setBackendStatus('connected');
    setBackendStorageLabel(healthRes.data.backend.storageLabel);

    // Sync MCP & Mode Flow honest checks in background (never fakes connected)
    void fetchBackendMcpStatus();
    void fetchBackendModeFlowStatus();

    // Refresh from backend when backend uses Firestore REST or client Firestore isn't verified yet
    if (
      firestoreStatusRef.current !== 'connected' ||
      (tasksRes.ok && tasksRes.data?.storageMode === 'firestore-rest')
    ) {
      setState((prev) => ({
        ...prev,
        tasks:
          tasksRes.reachable && tasksRes.ok && tasksRes.data
            ? tasksRes.data.tasks
            : prev.tasks,
        workers:
          workersRes.reachable && workersRes.ok && workersRes.data
            ? [
                ...workersRes.data.workers,
                ...prev.workers.filter(
                  (w) =>
                    w.isProjectAgent ||
                    !workersRes.data!.workers.some((bw) => bw.id === w.id),
                ),
              ]
            : prev.workers,
      }));
    }

    if (announce) {
      showToast(
        firestoreStatusRef.current === 'connected'
          ? 'Backend SIAP — Firestore permanen.'
          : healthRes.data.backend.storageMode === 'firestore-rest'
            ? 'Backend SIAP (Firestore REST) — masuk Google & probe untuk verifikasi permanen.'
            : 'Backend SIAP (pratinjau) — data sementara di memori.',
      );
    }
  }, [showToast]);

  useEffect(() => {
    void refreshBackend(false);
  }, [refreshBackend]);

  // Gerbang Authenticator: bila server mengonfigurasi gerbang dan belum ada
  // sesi sah, alihkan ke /login (hanya kolom kode). Bila gerbang belum
  // dikonfigurasi, perilaku lama (login Google opsional) tidak berubah.
  useEffect(() => {
    let cancelled = false;
    void fetch('/api/auth/totp/session', {credentials: 'same-origin'})
      .then((r) => (r.ok ? r.json() : null))
      .then((data: {configured?: boolean; authenticated?: boolean} | null) => {
        if (cancelled || !data) return;
        if (data.configured && !data.authenticated) {
          window.location.replace('/login');
          return;
        }
        setTotpAuthenticated(Boolean(data.authenticated));
      })
      .catch(() => {
        // Backend tidak terjangkau: mode lokal lama tetap jalan.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleTotpLogout = useCallback(async () => {
    try {
      await fetch('/api/auth/totp/logout', {
        method: 'POST',
        credentials: 'same-origin',
      });
    } catch {
      // Tetap alihkan ke gerbang; cookie kedaluwarsa sendiri di server.
    }
    window.location.replace('/login');
  }, []);

  const activeSession: ChatSession = useMemo(() => {
    return (
      state.sessions.find((s) => s.id === state.activeSessionId) ||
      state.sessions[0]
    );
  }, [state.sessions, state.activeSessionId]);

  const activeProject = useMemo(() => {
    if (!state.activeProjectId) return state.projects[0] || null;
    return (
      state.projects.find((p) => p.id === state.activeProjectId) ||
      state.projects[0] ||
      null
    );
  }, [state.projects, state.activeProjectId]);

  const activeWorkerCount = useMemo(
    () => state.workers.filter((w) => w.status === 'berjalan').length,
    [state.workers],
  );

  const activeDraft = state.drafts[activeSession.id] || '';

  const handleChangeDraft = useCallback(
    (text: string) => {
      setState((prev) => ({
        ...prev,
        drafts: {
          ...prev.drafts,
          [prev.activeSessionId]: text,
        },
      }));
      setDraftSavedAt(text.trim().length > 0 ? new Date().toISOString() : null);
    },
    [],
  );

  const handleNewSession = useCallback(() => {
    const now = new Date().toISOString();
    const newSession: ChatSession = {
      id: makeId('session'),
      title: 'Sesi Baru',
      createdAt: now,
      updatedAt: now,
      messages: [
        {
          id: makeId('msg'),
          role: 'assistant',
          timestamp: now,
          summary: 'Sesi orchestrator lokal baru siap menerima perintah.',
          content:
            'Kirim perintah, gunakan @ untuk mention, atau pilih salah satu kartu saran di atas.',
          sourceNote: HONEST_LABELS.localReplySource,
        },
      ],
    };
    setState((prev) => ({
      ...prev,
      sessions: [newSession, ...prev.sessions],
      activeSessionId: newSession.id,
    }));
    setActiveView('chat');
    runFirestoreSync(async (uid) => {
      await upsertFirestoreChat(uid, newSession);
      await appendFirestoreChatMessage(uid, newSession.id, newSession.messages[0]);
    });
    showToast('Sesi Orchestrator Baru dibuat.');
  }, [showToast, runFirestoreSync]);

  // Global keyboard shortcuts: Ctrl/Cmd+K, Ctrl/Cmd+Shift+O, Esc with focus restoration
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const mod = e.ctrlKey || e.metaKey;
      if (mod && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        lastFocusRef.current = document.activeElement as HTMLElement | null;
        setPaletteOpen((prev) => !prev);
        return;
      }
      if (mod && e.shiftKey && e.key.toLowerCase() === 'o') {
        e.preventDefault();
        handleNewSession();
        return;
      }
      if (e.key === 'Escape') {
        if (paletteOpen) {
          e.preventDefault();
          setPaletteOpen(false);
          requestAnimationFrame(() => lastFocusRef.current?.focus());
          return;
        }
        if (mobileSidebarOpen) {
          e.preventDefault();
          setMobileSidebarOpen(false);
          requestAnimationFrame(() => mobileMenuBtnRef.current?.focus());
          return;
        }
        if (rightPanelOpen) {
          e.preventDefault();
          setRightPanelOpen(false);
          requestAnimationFrame(() => panelToggleBtnRef.current?.focus());
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [paletteOpen, mobileSidebarOpen, rightPanelOpen, handleNewSession]);

  // Send message / deterministic local orchestrator (logic untouched)
  const handleSendMessage = useCallback(
    (payload: {
      text: string;
      mentions: MentionItem[];
      attachments: AttachmentMeta[];
    }) => {
      const now = new Date().toISOString();
      const rawText = payload.text;
      const fallbackText =
        rawText ||
        (payload.attachments.length > 0
          ? `Lampiran dikirim: ${payload.attachments.map((a) => a.name).join(', ')}`
          : '');

      if (!fallbackText) return;

      const routing = routeTask(fallbackText);
      const parsedAssign = parseAssignCommand(rawText);

      // Anti-dobel pesan: kiriman identik berurutan (selain health T0) tidak
      // menambah gelembung pengguna/jawaban kedua.
      if (routing.tier !== 'T0') {
        const activeSession = stateRef.current.sessions.find(
          (s) => s.id === stateRef.current.activeSessionId,
        );
        const msgs = activeSession?.messages ?? [];
        const lastUserIdx = msgs.map((m) => m.role).lastIndexOf('user');
        if (
          lastUserIdx >= 0 &&
          msgs[lastUserIdx].content.trim() === fallbackText.trim() &&
          msgs.slice(lastUserIdx + 1).some((m) => m.role === 'assistant')
        ) {
          showToast('Pesan identik sudah tercatat — tidak digandakan.');
          return;
        }
      }

      const userMsg: ChatMessage = {
        id: makeId('msg'),
        role: 'user',
        content: fallbackText,
        timestamp: now,
        mentions: payload.mentions.length > 0 ? payload.mentions : undefined,
        attachments:
          payload.attachments.length > 0 ? payload.attachments : undefined,
        routing,
      };

      // Show user message immediately, clear draft, show "Memproses…" briefly
      setState((prev) => {
        const nextDrafts = {...prev.drafts};
        delete nextDrafts[prev.activeSessionId];
        return {
          ...prev,
          drafts: nextDrafts,
          sessions: prev.sessions.map((s) => {
            if (s.id !== prev.activeSessionId) return s;
            const isDefaultTitle =
              s.title === 'Orchestrator Utama' || s.title === 'Sesi Baru';
            const nextTitle =
              isDefaultTitle && rawText
                ? rawText.slice(0, 38) + (rawText.length > 38 ? '…' : '')
                : s.title;
            return {
              ...s,
              title: nextTitle,
              updatedAt: now,
              messages: [...s.messages, userMsg],
            };
          }),
        };
      });
      setDraftSavedAt(null);
      setIsProcessing(true);

      const attachmentSummary =
        payload.attachments.length > 0
          ? payload.attachments
              .map((a) => {
                if (a.analysis) {
                  const risk =
                    a.analysis.sensitiveMatches.length > 0
                      ? `temuan sensitif: ${a.analysis.sensitiveMatches.join(', ')}`
                      : 'tanpa pola rahasia terdeteksi';
                  return `${a.name} (${a.analysis.lines} baris, ${risk})`;
                }
                return `${a.name} (${a.note})`;
              })
              .join('; ')
          : undefined;

      const mentionSummary =
        payload.mentions.length > 0
          ? payload.mentions.map((m) => `@${m.label} [${m.status}]`).join(', ')
          : undefined;

      const replyTs = () => new Date().toISOString();

      if (processingTimerRef.current) {
        window.clearTimeout(processingTimerRef.current);
      }

      processingTimerRef.current = window.setTimeout(() => {
        const current = stateRef.current;
        let nextWorkers = [...current.workers];
        let nextTasks = [...current.tasks];
        let replyContent = '';
        let summary = '';
        let healthItems: HealthStatusItem[] | undefined;
        let taskCreatedId: string | undefined;
        let newlyCreatedTask: (typeof nextTasks)[number] | undefined;
        let matchedAssignWorker: (typeof nextWorkers)[number] | undefined;
        let replayedExistingTask: (typeof nextTasks)[number] | undefined;
        let assignedIdemKey: string | undefined;

        const isOnlineNow = navigator.onLine;
        const hasUser = Boolean(userUidRef.current);
        const useBackendRest = Boolean(
          backendStatus === 'connected' && hasUser && isOnlineNow,
        );
        const canClientSync = Boolean(
          hasUser && probeVerifiedRef.current && firestoreStatusRef.current === 'connected' && isOnlineNow,
        );
        const initialTaskSyncState =
          useBackendRest || canClientSync
            ? ('syncing' as const)
            : hasUser
              ? ('pending' as const)
              : ('local' as const);

        const lower = fallbackText.toLowerCase();
        const isWorkerStatusQuery = /lihat\s+status\s+worker|status\s+worker/.test(
          lower,
        );
        const isMcpFlowQuery =
          /status\s+mcp|mode\s+flow/.test(lower) && !parsedAssign.isCommand;

        if (parsedAssign.isCommand) {
          const targetWorker = nextWorkers.find(
            (w) =>
              w.name.toLowerCase() === parsedAssign.workerQuery.toLowerCase() ||
              w.name.toLowerCase().includes(parsedAssign.workerQuery.toLowerCase()),
          );

          if (!targetWorker) {
            summary = `Worker "${parsedAssign.workerQuery}" tidak ditemukan di daftar lokal.`;
            replyContent = [
              `Worker yang tersedia: ${nextWorkers.map((w) => w.name).join(', ')}.`,
              'Contoh: tugaskan Produksi: cek health komponen',
            ].join('\n');
          } else {
            matchedAssignWorker = targetWorker;
            const idemKey = buildTaskPayloadIdempotencyKey(
              targetWorker.name,
              parsedAssign.taskText,
            );
            assignedIdemKey = idemKey;
            const fingerprint = buildTaskFingerprint(
              targetWorker.name,
              parsedAssign.taskText,
            );
            const existingTask = nextTasks.find(
              (t) =>
                (t.idempotencyKey && t.idempotencyKey === idemKey) ||
                buildTaskFingerprint(t.workerName, t.title) === fingerprint,
            );

            if (existingTask) {
              // End-to-end idempotency: never create a duplicate task for identical payload
              replayedExistingTask = existingTask;
              taskCreatedId = existingTask.id;
              summary = `Tugas identik sudah ada untuk ${existingTask.workerName} (idempoten — tidak digandakan).`;
              replyContent = [
                `Judul tugas: ${existingTask.title}`,
                `ID tugas: ${existingTask.id}`,
                `Status saat ini: ${existingTask.status} · ${existingTask.tier} ${existingTask.decision}`,
                `Alasan: Kiriman ulang terdeteksi identik; mengembalikan tugas yang sudah ada tanpa membuat duplikat.`,
              ].join('\n');
            } else {
              const taskRouting = routeTask(parsedAssign.taskText);
              const currentActive = nextWorkers.filter(
                (w) => w.status === 'berjalan',
              ).length;
              const prodFlag = isProductionTask(
                parsedAssign.taskText,
                targetWorker.name,
              );

              if (taskRouting.decision === 'DENY') {
                const deniedId = makeId('task');
                taskCreatedId = deniedId;
                newlyCreatedTask = {
                  id: deniedId,
                  idempotencyKey: idemKey,
                  title: parsedAssign.taskText,
                  workerId: targetWorker.id,
                  workerName: targetWorker.name,
                  status: 'cancelled',
                  reason: `Ditolak policy (${taskRouting.reasonCode}): ${taskRouting.reason}`,
                  tier: taskRouting.tier,
                  decision: 'DENY',
                  isProductionHandoff: prodFlag,
                  qcStatus: prodFlag ? 'ditolak' : 'belum-perlu',
                  syncState: initialTaskSyncState,
                  createdAt: now,
                  updatedAt: now,
                  transitions: [
                    {at: now, from: 'baru', to: 'cancelled', reason: taskRouting.reason},
                  ],
                };
                nextTasks = [newlyCreatedTask, ...nextTasks];
                summary = `Tugas untuk ${targetWorker.name} ditolak oleh gerbang policy (${taskRouting.reasonCode}).`;
                replyContent = [
                  `Keputusan rute: ${taskRouting.tier} · DENY`,
                  `Kode policy: ${taskRouting.reasonCode} (${taskRouting.ruleMatched})`,
                  `Alasan: ${taskRouting.reason}`,
                ].join('\n');
              } else {
                const canRunNow =
                  targetWorker.status === 'berjalan' ||
                  currentActive < MAX_ACTIVE_WORKERS;
                const initialStatus: TaskStatus = canRunNow ? 'running' : 'queued';
                const initReason = canRunNow
                  ? `Ditugaskan via orchestrator ke ${targetWorker.name} (${taskRouting.tier} ALLOW).`
                  : `WIP maksimum ${MAX_ACTIVE_WORKERS} worker aktif tercapai; tugas masuk antrean queued.`;

                const newId = makeId('task');
                taskCreatedId = newId;
                newlyCreatedTask = {
                  id: newId,
                  idempotencyKey: idemKey,
                  title: parsedAssign.taskText,
                  workerId: targetWorker.id,
                  workerName: targetWorker.name,
                  status: initialStatus,
                  reason: initReason,
                  tier: taskRouting.tier,
                  decision: 'ALLOW',
                  isProductionHandoff: prodFlag,
                  qcStatus: prodFlag ? 'menunggu-qc' : 'belum-perlu',
                  syncState: initialTaskSyncState,
                  createdAt: now,
                  updatedAt: now,
                  transitions: [
                    {at: now, from: 'baru', to: initialStatus, reason: initReason},
                  ],
                };
                nextTasks = [newlyCreatedTask, ...nextTasks];

                if (canRunNow) {
                  nextWorkers = nextWorkers.map((w) =>
                    w.id === targetWorker.id
                      ? {
                          ...w,
                          status: 'berjalan',
                          statusReason: `Mengerjakan tugas: ${parsedAssign.taskText.slice(0, 60)}`,
                        }
                      : w,
                  );
                }

                summary = `Tugas nyata dibuat untuk ${targetWorker.name} dengan status ${initialStatus}.`;
                replyContent = [
                  `Judul tugas: ${parsedAssign.taskText}`,
                  `Status awal: ${initialStatus} · ${taskRouting.tier} ALLOW`,
                  `Alasan: ${initReason}`,
                  prodFlag
                    ? 'Handoff produksi: wajib QC worker terpisah + bukti sebelum lolos.'
                    : '',
                ]
                  .filter(Boolean)
                  .join('\n');
              }
            }
          }
        } else if (isWorkerStatusQuery) {
          const activeCnt = nextWorkers.filter((w) => w.status === 'berjalan').length;
          summary = `${nextWorkers.length} worker lokal terdaftar · ${activeCnt}/${MAX_ACTIVE_WORKERS} sedang berjalan.`;
          healthItems = nextWorkers.map((w) => ({
            name: w.name,
            status: w.status === 'terblokir' ? 'BLOCKED' : 'SIAP',
            detail: `${w.status} · ${w.statusReason}`,
          }));
          replyContent = buildLocalAssistantReply({
            userText: fallbackText,
            routing,
            workers: nextWorkers,
            activeCount: activeCnt,
            attachmentSummary,
            mentionSummary,
          });
        } else if (isMcpFlowQuery) {
          summary = 'Layanan eksternal MCP dan Mode Flow belum terhubung ke antarmuka lokal ini.';
          healthItems = [
            ...current.plugins.map((p) => ({
              name: p.name,
              status: 'NOT VERIFIED' as const,
              detail: `${p.enabled ? 'Aktif lokal' : 'Nonaktif lokal'} · layanan VPS terpisah`,
            })),
            {
              name: 'Mode Flow',
              status: 'NOT VERIFIED' as const,
              detail: `Pilihan saat ini: ${current.settings.flowMode === 'mode-flow' ? 'Mode Flow' : 'Lokal'} · VPS belum terhubung`,
            },
            {
              name: 'Reasoning model besar',
              status: 'BLOCKED' as const,
              detail: HONEST_LABELS.bigModel,
            },
          ];
          replyContent = buildLocalAssistantReply({
            userText: fallbackText,
            routing,
            workers: nextWorkers,
            activeCount: nextWorkers.filter((w) => w.status === 'berjalan').length,
            attachmentSummary,
            mentionSummary,
          });
        } else {
          const activeCnt = nextWorkers.filter((w) => w.status === 'berjalan').length;
          if (routing.tier === 'T0' && routing.decision === 'ALLOW') {
            const isVerifiedPermanent =
              isOnlineNow &&
              probeVerifiedRef.current &&
              firestoreStatusRef.current === 'connected';
            summary = `Pemeriksaan health selesai: ${
              isVerifiedPermanent
                ? 'Backend SIAP — Firestore permanen'
                : isOnlineNow && backendStatus === 'connected'
                  ? 'Backend SIAP (pratinjau)'
                  : 'Offline — tersimpan lokal (fallback)'
            }, ${activeCnt}/${MAX_ACTIVE_WORKERS} worker aktif, layanan VPS belum terhubung.`;
            healthItems = [
              {
                name: isVerifiedPermanent
                  ? 'Backend RusaAi (Firestore)'
                  : 'Backend RusaAi (pratinjau)',
                status:
                  isVerifiedPermanent || (isOnlineNow && backendStatus === 'connected')
                    ? 'SIAP'
                    : 'NOT VERIFIED',
                detail: isVerifiedPermanent
                  ? 'Backend SIAP — Firestore permanen (us-east1, probe tulis-baca lulus).'
                  : isOnlineNow && backendStatus === 'connected'
                    ? backendStorageLabel
                    : 'Mode lokal aktif. Data hanya di perangkat ini (sementara).',
              },
              {
                name: 'Cloud Firestore (us-east1)',
                status: isVerifiedPermanent ? 'SIAP' : 'NOT VERIFIED',
                detail: isVerifiedPermanent
                  ? 'Probe tulis-baca lulus dari server Firestore (paket Spark).'
                  : firestoreStatusRef.current === 'error'
                    ? 'Probe gagal atau izin/kuota bermasalah — memakai penyimpanan lokal sementara.'
                    : 'Belum masuk Google — masuk lewat Dashboard atau Menu untuk verifikasi permanen.',
              },
              {
                name: 'RusaAi lokal',
                status: 'SIAP',
                detail: `localStorage aktif · Rp0 · ${nextWorkers.length} worker`,
              },
              {
                name: 'Verity MCP',
                status: 'NOT VERIFIED',
                detail: 'Layanan terpisah di VPS, belum terhubung',
              },
              {
                name: 'Zero-Cost Studio MCP',
                status: 'NOT VERIFIED',
                detail: 'Layanan terpisah di VPS, belum terhubung',
              },
              {
                name: 'Mode Flow',
                status: 'NOT VERIFIED',
                detail: 'VPS Mode Flow belum terhubung',
              },
              {
                name: 'Reasoning model besar',
                status: 'BLOCKED',
                detail: HONEST_LABELS.bigModel,
              },
            ];
          } else {
            summary = `${routing.tier} · ${routing.decision} — ${routing.reason}`;
            if (routing.decision === 'ALLOW') {
              const idemKey = buildTaskPayloadIdempotencyKey('Orchestrator', fallbackText);
              const fingerprint = buildTaskFingerprint('Orchestrator', fallbackText);
              const existing = nextTasks.find(
                (t) =>
                  (t.idempotencyKey && t.idempotencyKey === idemKey) ||
                  buildTaskFingerprint(t.workerName, t.title) === fingerprint,
              );
              if (existing) {
                taskCreatedId = existing.id;
              } else {
                const newId = makeId('task');
                taskCreatedId = newId;
                newlyCreatedTask = {
                  id: newId,
                  idempotencyKey: idemKey,
                  title: fallbackText,
                  workerId: 'orchestrator',
                  workerName: 'Orchestrator',
                  status: 'queued',
                  reason: `Perintah chat tercatat sebagai tugas orchestrator (${routing.tier} ALLOW).`,
                  tier: routing.tier,
                  decision: 'ALLOW',
                  isProductionHandoff: false,
                  qcStatus: 'belum-perlu',
                  syncState: initialTaskSyncState,
                  createdAt: now,
                  updatedAt: now,
                  transitions: [
                    {at: now, from: 'baru', to: 'queued', reason: 'Dibuat dari perintah chat.'},
                  ],
                };
                nextTasks = [newlyCreatedTask, ...nextTasks];
              }
            }
          }

          replyContent = buildLocalAssistantReply({
            userText: fallbackText,
            routing,
            workers: nextWorkers,
            activeCount: activeCnt,
            attachmentSummary,
            mentionSummary,
          });
        }

        const assistantMsg: ChatMessage = {
          id: makeId('msg'),
          role: 'assistant',
          summary,
          healthItems,
          content: replyContent,
          timestamp: replyTs(),
          routing,
          taskCreatedId,
          sourceNote: HONEST_LABELS.localReplySource,
        };

        const targetSession = current.sessions.find(
          (s) => s.id === current.activeSessionId,
        );
        const updatedSession: ChatSession | undefined = targetSession
          ? {
              ...targetSession,
              updatedAt: assistantMsg.timestamp,
              messages: [...targetSession.messages, assistantMsg],
            }
          : undefined;

        setState((prev) => ({
          ...prev,
          workers: nextWorkers,
          tasks: nextTasks,
          sessions: prev.sessions.map((s) =>
            s.id === prev.activeSessionId
              ? {...s, updatedAt: assistantMsg.timestamp, messages: [...s.messages, assistantMsg]}
              : s,
          ),
        }));

        // Run side effects STRICTLY OUTSIDE React state updater (prevents StrictMode double-writes)
        if (updatedSession && canClientSync) {
          runFirestoreSync(async (uid) => {
            await upsertFirestoreChat(uid, updatedSession);
            await appendFirestoreChatMessage(uid, updatedSession.id, userMsg);
            await appendFirestoreChatMessage(uid, updatedSession.id, assistantMsg);
            await appendFirestoreAudit(uid, {
              kind: 'routing',
              input: fallbackText,
              decision: routing.decision,
              tier: routing.tier,
              reasonCode: routing.reasonCode,
              reason: routing.reason,
            });
            if (newlyCreatedTask && !useBackendRest) {
              await createFirestoreTask(uid, newlyCreatedTask);
              const uw = nextWorkers.find((w) => w.id === newlyCreatedTask!.workerId);
              if (uw && newlyCreatedTask.status === 'running') {
                await updateFirestoreWorkerStatus(uw.id, uw.status, uw.statusReason);
              }
              setTaskSyncState(newlyCreatedTask.id, 'saved');
            }
          });
        }

        if (newlyCreatedTask && matchedAssignWorker && assignedIdemKey && useBackendRest) {
          const tempId = newlyCreatedTask.id;
          const idemKey = assignedIdemKey;
          startItemWatchdog(`task:${tempId}`, () =>
            setTaskSyncState(tempId, 'failed', 'Waktu sinkronisasi habis'),
          );
          void createBackendTask(
            {
              title: newlyCreatedTask.title,
              workerId: matchedAssignWorker.id,
              workerName: matchedAssignWorker.name,
              isProductionHandoff: newlyCreatedTask.isProductionHandoff,
            },
            idemKey,
          ).then((res) => {
            clearItemWatchdog(`task:${tempId}`);
            if (!res.reachable) {
              setBackendStatus('offline');
              setBackendStorageLabel('Mode lokal (backend tidak terhubung)');
              pushOfflineJob({
                id: makeId('job'),
                kind: 'task_create',
                idempotencyKey: idemKey,
                itemId: tempId,
                task: newlyCreatedTask!,
                enqueuedAt: Date.now(),
              });
              setTaskSyncState(tempId, 'pending', 'Backend tidak terhubung — masuk antrean.');
              return;
            }
            if (res.ok && res.data) {
              const savedTask = {...res.data.task, syncState: 'saved' as const};
              setState((prev) => {
                const fp = buildTaskFingerprint(savedTask.workerName, savedTask.title);
                const withoutDupe = prev.tasks.filter(
                  (t) =>
                    t.id !== tempId &&
                    t.id !== savedTask.id &&
                    !(t.idempotencyKey && t.idempotencyKey === savedTask.idempotencyKey) &&
                    buildTaskFingerprint(t.workerName, t.title) !== fp,
                );
                return {
                  ...prev,
                  tasks: [savedTask, ...withoutDupe],
                };
              });
              return;
            }
            if (res.errorCode === 'QUOTA_EXCEEDED') {
              setQuotaExhausted(true);
            }
            setTaskSyncState(
              tempId,
              'failed',
              res.errorMessage || 'Gagal menyimpan tugas ke Firestore REST.',
            );
          });
        } else if (newlyCreatedTask && hasUser && !useBackendRest && !canClientSync) {
          pushOfflineJob({
            id: makeId('job'),
            kind: 'task_create',
            idempotencyKey: newlyCreatedTask.idempotencyKey || assignedIdemKey || `idem-${newlyCreatedTask.id}`,
            itemId: newlyCreatedTask.id,
            task: newlyCreatedTask,
            enqueuedAt: Date.now(),
          });
        }

        setIsProcessing(false);
        showToast(
          replayedExistingTask
            ? 'Tugas identik sudah ada — tidak dibuat duplikat.'
            : useBackendRest
              ? 'Perintah dikirim & disimpan via Firestore REST.'
              : canClientSync
                ? 'Perintah diproses & disimpan ke Firestore permanen.'
                : backendStatus === 'connected'
                  ? 'Perintah terkirim (mode pratinjau/lokal).'
                  : 'Perintah terkirim dan diproses lokal.',
        );
      }, 180);
    },
    [
      showToast,
      backendStatus,
      backendStorageLabel,
      runFirestoreSync,
      startItemWatchdog,
      clearItemWatchdog,
      setTaskSyncState,
      pushOfflineJob,
    ],
  );

  // Delete session with 5-second Undo toast
  const handleDeleteSession = useCallback(
    (id: string) => {
      if (state.sessions.length <= 1) return;
      const target = state.sessions.find((s) => s.id === id);
      if (!target) return;

      const snapshot = {
        sessions: state.sessions,
        activeSessionId: state.activeSessionId,
        drafts: state.drafts,
        deletedTitle: target.title,
      };

      setState((prev) => {
        if (prev.sessions.length <= 1) return prev;
        const nextSessions = prev.sessions.filter((s) => s.id !== id);
        const nextDrafts = {...prev.drafts};
        delete nextDrafts[id];
        return {
          ...prev,
          sessions: nextSessions,
          drafts: nextDrafts,
          activeSessionId:
            prev.activeSessionId === id ? nextSessions[0].id : prev.activeSessionId,
        };
      });

      showToast(`Chat "${snapshot.deletedTitle}" dihapus.`, {
        durationMs: 5000,
        undoLabel: 'Urungkan',
        onUndo: () => {
          setState((prev) => ({
            ...prev,
            sessions: snapshot.sessions,
            activeSessionId: snapshot.activeSessionId,
            drafts: snapshot.drafts,
          }));
          setToast(null);
        },
      });
    },
    [state.sessions, state.activeSessionId, state.drafts, showToast],
  );

  // Worker & task handlers
  const handleCreateWorker = useCallback(
    (data: {name: string; role: string; charter: string}) => {
      const name = data.name.trim();
      const role = data.role.trim();
      const charter = data.charter.trim();
      if (!name || !role || !charter) {
        return {ok: false, message: 'Nama, peran, dan charter singkat wajib diisi.'};
      }
      if (state.workers.some((w) => w.name.toLowerCase() === name.toLowerCase())) {
        return {ok: false, message: `Worker bernama "${name}" sudah terdaftar.`};
      }
      const now = new Date().toISOString();
      const newWorker = {
        id: makeId('worker'),
        name,
        role,
        charter,
        status: 'siap' as const,
        statusReason: 'Baru dibuat — menunggu penugasan pertama.',
        createdAt: now,
      };
      setState((prev) => ({
        ...prev,
        workers: [...prev.workers, newWorker],
      }));
      runFirestoreSync((uid) => createFirestoreWorker(uid, newWorker));
      showToast(
        firestoreStatusRef.current === 'connected'
          ? `Worker "${name}" disimpan ke Firestore.`
          : `Worker "${name}" tersimpan lokal.`,
      );
      return {ok: true, message: `Worker "${name}" berhasil dibuat.`};
    },
    [state.workers, showToast, runFirestoreSync],
  );

  const handleUpdateWorkerStatus = useCallback(
    (workerId: string, status: WorkerStatus, reason: string) => {
      const target = state.workers.find((w) => w.id === workerId);
      if (!target) return {ok: false, message: 'Worker tidak ditemukan.'};
      if (status === 'berjalan' && target.status !== 'berjalan') {
        const runningCount = state.workers.filter((w) => w.status === 'berjalan').length;
        if (runningCount >= MAX_ACTIVE_WORKERS) {
          return {
            ok: false,
            message: `Ditolak: WIP maksimum ${MAX_ACTIVE_WORKERS} worker aktif tercapai (${runningCount}/${MAX_ACTIVE_WORKERS}).`,
          };
        }
      }
      setState((prev) => ({
        ...prev,
        workers: prev.workers.map((w) =>
          w.id === workerId ? {...w, status, statusReason: reason} : w,
        ),
      }));
      runFirestoreSync(() => updateFirestoreWorkerStatus(workerId, status, reason));
      return {ok: true, message: `Status ${target.name} diubah ke ${status}.`};
    },
    [state.workers, runFirestoreSync],
  );

  const handleAssignTask = useCallback(
    (data: {workerId: string; title: string; isProductionHandoff: boolean}) => {
      const worker = state.workers.find((w) => w.id === data.workerId);
      if (!worker) return {ok: false, message: 'Worker tidak ditemukan.'};
      const routing = routeTask(data.title);
      const now = new Date().toISOString();
      const runningCount = state.workers.filter((w) => w.status === 'berjalan').length;

      const taskId = makeId('task');
      const idempotencyKey = buildTaskPayloadIdempotencyKey(worker.name, data.title);
      const fingerprint = buildTaskFingerprint(worker.name, data.title);
      const duplicate = state.tasks.find(
        (t) =>
          (t.idempotencyKey && t.idempotencyKey === idempotencyKey) ||
          buildTaskFingerprint(t.workerName, t.title) === fingerprint,
      );
      if (duplicate) {
        showToast('Tugas identik sudah ada — tidak dibuat duplikat.');
        return {
          ok: true,
          message: `Tugas identik sudah ada (${duplicate.status}) — mengembalikan tugas yang sudah ada.`,
        };
      }
      const useRestCheck = Boolean(
        backendStatus === 'connected' && userUidRef.current && navigator.onLine,
      );
      const canSyncNow = Boolean(userUidRef.current && probeVerifiedRef.current && navigator.onLine);
      const initialSyncState =
        useRestCheck || canSyncNow
          ? ('syncing' as const)
          : userUidRef.current
            ? ('pending' as const)
            : ('local' as const);

      if (routing.decision === 'DENY') {
        const deniedTask = {
          id: taskId,
          idempotencyKey,
          title: data.title,
          workerId: worker.id,
          workerName: worker.name,
          status: 'cancelled' as const,
          reason: `Ditolak policy (${routing.reasonCode}): ${routing.reason}`,
          tier: routing.tier,
          decision: 'DENY' as const,
          isProductionHandoff: data.isProductionHandoff,
          qcStatus: (data.isProductionHandoff ? 'ditolak' : 'belum-perlu') as
            | 'ditolak'
            | 'belum-perlu',
          syncState: initialSyncState,
          createdAt: now,
          updatedAt: now,
          transitions: [
            {at: now, from: 'baru' as const, to: 'cancelled' as const, reason: routing.reason},
          ],
        };
        setState((prev) => ({
          ...prev,
          tasks: [deniedTask, ...prev.tasks],
        }));
        if (canSyncNow) {
          startItemWatchdog(`task:${taskId}`, () =>
            setTaskSyncState(taskId, 'failed', 'Waktu sinkronisasi habis'),
          );
          runFirestoreSync(
            async (uid) => {
              await createFirestoreTask(uid, deniedTask);
              await appendFirestoreAudit(uid, {
                kind: 'policy',
                input: data.title,
                decision: 'DENY',
                tier: routing.tier,
                reasonCode: routing.reasonCode,
                reason: routing.reason,
              });
              clearItemWatchdog(`task:${taskId}`);
              setTaskSyncState(taskId, 'saved');
            },
            {
              onFail: (msg) => {
                clearItemWatchdog(`task:${taskId}`);
                setTaskSyncState(taskId, 'failed', msg);
              },
            },
          );
        } else if (userUidRef.current) {
          pushOfflineJob({
            id: makeId('job'),
            kind: 'task_create',
            idempotencyKey,
            itemId: taskId,
            task: deniedTask,
            enqueuedAt: Date.now(),
          });
        }
        return {
          ok: false,
          message: `Tugas ditolak policy (${routing.reasonCode}) dan dicatat sebagai cancelled.`,
        };
      }

      const canStart = worker.status === 'berjalan' || runningCount < MAX_ACTIVE_WORKERS;
      const initialStatus: TaskStatus = canStart ? 'running' : 'queued';
      const reason = canStart
        ? `Dimulai pada ${worker.name} (${routing.tier} ALLOW).`
        : `WIP maksimum ${MAX_ACTIVE_WORKERS} worker aktif tercapai — tugas masuk antrean queued.`;

      const newTask = {
        id: taskId,
        idempotencyKey,
        title: data.title,
        workerId: worker.id,
        workerName: worker.name,
        status: initialStatus,
        reason,
        tier: routing.tier,
        decision: 'ALLOW' as const,
        isProductionHandoff: data.isProductionHandoff,
        qcStatus: (data.isProductionHandoff ? 'menunggu-qc' : 'belum-perlu') as
          | 'menunggu-qc'
          | 'belum-perlu',
        syncState: initialSyncState,
        createdAt: now,
        updatedAt: now,
        transitions: [{at: now, from: 'baru' as const, to: initialStatus, reason}],
      };

      setState((prev) => ({
        ...prev,
        workers: canStart
          ? prev.workers.map((w) =>
              w.id === worker.id
                ? {...w, status: 'berjalan', statusReason: `Mengerjakan: ${data.title.slice(0, 56)}`}
                : w,
            )
          : prev.workers,
        tasks: [newTask, ...prev.tasks],
      }));

      const useBackendRest = Boolean(
        backendStatus === 'connected' && userUidRef.current && navigator.onLine,
      );

      if (useBackendRest) {
        startItemWatchdog(`task:${taskId}`, () =>
          setTaskSyncState(taskId, 'failed', 'Waktu sinkronisasi habis'),
        );
        void createBackendTask(
          {
            title: data.title,
            workerId: worker.id,
            workerName: worker.name,
            isProductionHandoff: data.isProductionHandoff,
          },
          idempotencyKey,
        ).then((res) => {
          clearItemWatchdog(`task:${taskId}`);
          if (!res.reachable) {
            setBackendStatus('offline');
            setBackendStorageLabel('Mode lokal (backend tidak terhubung)');
            pushOfflineJob({
              id: makeId('job'),
              kind: 'task_create',
              idempotencyKey,
              itemId: taskId,
              task: newTask,
              enqueuedAt: Date.now(),
            });
            setTaskSyncState(taskId, 'pending', 'Backend tidak terhubung — masuk antrean.');
            return;
          }
          if (res.ok && res.data) {
            const savedTask = {...res.data.task, syncState: 'saved' as const};
            setState((prev) => ({
              ...prev,
              tasks: prev.tasks.map((t) => (t.id === taskId ? savedTask : t)),
            }));
            return;
          }
          if (res.errorCode === 'QUOTA_EXCEEDED') {
            setQuotaExhausted(true);
          }
          setTaskSyncState(taskId, 'failed', res.errorMessage || 'Gagal menyimpan ke backend.');
        });
      } else if (canSyncNow) {
        startItemWatchdog(`task:${taskId}`, () =>
          setTaskSyncState(taskId, 'failed', 'Waktu sinkronisasi habis'),
        );
        runFirestoreSync(
          async (uid) => {
            await createFirestoreTask(uid, newTask);
            if (canStart) {
              await updateFirestoreWorkerStatus(
                worker.id,
                'berjalan',
                `Mengerjakan: ${data.title.slice(0, 56)}`,
              );
            }
            await appendFirestoreAudit(uid, {
              kind: 'task',
              input: data.title,
              decision: 'ALLOW',
              tier: routing.tier,
              reasonCode: routing.reasonCode,
              reason,
            });
            clearItemWatchdog(`task:${taskId}`);
            setTaskSyncState(taskId, 'saved');
          },
          {
            onFail: (msg) => {
              clearItemWatchdog(`task:${taskId}`);
              setTaskSyncState(taskId, 'failed', msg);
            },
          },
        );
      } else if (userUidRef.current) {
        pushOfflineJob({
          id: makeId('job'),
          kind: 'task_create',
          idempotencyKey,
          itemId: taskId,
          task: newTask,
          enqueuedAt: Date.now(),
        });
      }

      showToast(
        useBackendRest
          ? `Menyimpan tugas via Firestore REST untuk ${worker.name}...`
          : canSyncNow
            ? `Tugas disimpan ke Firestore untuk ${worker.name}.`
            : userUidRef.current
              ? `Offline — tugas masuk antrean untuk ${worker.name}.`
              : `Tugas disimpan lokal sementara untuk ${worker.name}.`,
      );
      return {
        ok: canStart,
        message: canStart
          ? `Tugas ditugaskan ke ${worker.name} (status: running).`
          : `Ditolak jalan langsung: ${reason}`,
      };
    },
    [
      state.workers,
      showToast,
      backendStatus,
      runFirestoreSync,
      startItemWatchdog,
      clearItemWatchdog,
      setTaskSyncState,
      pushOfflineJob,
    ],
  );

  const handleTransitionTask = useCallback(
    (taskId: string, nextStatus: TaskStatus, reason: string) => {
      const task = state.tasks.find((t) => t.id === taskId);
      if (!task) return {ok: false, message: 'Tugas tidak ditemukan.'};
      if (task.status === nextStatus) {
        return {ok: true, message: `Tugas sudah berstatus ${nextStatus}.`};
      }
      if (!canTransitionTaskStatus(task.status, nextStatus)) {
        const allowed = getAllowedNextStatuses(task.status);
        return {
          ok: false,
          message: isTerminalTaskStatus(task.status)
            ? `Status ${task.status} bersifat final dan tidak dapat diubah.`
            : `Transisi ${task.status} → ${nextStatus} tidak sah. Yang sah: ${allowed.join(', ')}.`,
        };
      }
      if (nextStatus === 'running') {
        const runningWorkers = state.workers.filter((w) => w.status === 'berjalan');
        const workerAlreadyRunning = runningWorkers.some((w) => w.id === task.workerId);
        if (!workerAlreadyRunning && runningWorkers.length >= MAX_ACTIVE_WORKERS) {
          return {
            ok: false,
            message: `Ditolak: WIP maksimum ${MAX_ACTIVE_WORKERS} worker aktif tercapai.`,
          };
        }
      }

      const now = new Date().toISOString();
      const canSyncNow = Boolean(userUidRef.current && probeVerifiedRef.current && navigator.onLine);
      const nextWorkerStatus: WorkerStatus =
        nextStatus === 'running'
          ? 'berjalan'
          : nextStatus === 'waiting'
            ? 'menunggu'
            : nextStatus === 'failed' || nextStatus === 'cancelled'
              ? 'terblokir'
              : nextStatus === 'completed'
                ? 'selesai'
                : 'siap';
      const nextWorkerReason =
        nextStatus === 'running'
          ? `Menjalankan: ${task.title.slice(0, 48)}`
          : nextStatus === 'waiting'
            ? `Menunggu tindak lanjut: ${task.title.slice(0, 48)}`
            : nextStatus === 'failed' || nextStatus === 'cancelled'
              ? reason
              : nextStatus === 'completed'
                ? `Tugas selesai: ${task.title.slice(0, 48)}`
                : 'Tugas masuk antrean queued.';

      setState((prev) => ({
        ...prev,
        tasks: prev.tasks.map((t) =>
          t.id === taskId
            ? {
                ...t,
                status: nextStatus,
                reason,
                syncState: canSyncNow
                  ? 'syncing'
                  : userUidRef.current
                    ? 'pending'
                    : 'local',
                updatedAt: now,
                transitions: [...t.transitions, {at: now, from: t.status, to: nextStatus, reason}],
              }
            : t,
        ),
        workers: prev.workers.map((w) =>
          w.id === task.workerId
            ? {...w, status: nextWorkerStatus, statusReason: nextWorkerReason}
            : w,
        ),
      }));

      const useBackendRest = Boolean(
        backendStatus === 'connected' && userUidRef.current && navigator.onLine,
      );

      if (useBackendRest) {
        startItemWatchdog(`task:${taskId}`, () =>
          setTaskSyncState(taskId, 'failed', 'Waktu sinkronisasi habis'),
        );
        void patchBackendTask(taskId, {status: nextStatus, reason}).then((res) => {
          clearItemWatchdog(`task:${taskId}`);
          if (!res.reachable) {
            setBackendStatus('offline');
            setBackendStorageLabel('Mode lokal (backend tidak terhubung)');
            setTaskSyncState(taskId, 'pending', 'Backend tidak terhubung — masuk antrean.');
            pushOfflineJob({
              id: makeId('job'),
              kind: 'task_transition',
              idempotencyKey: `tr-${taskId}-${nextStatus}-${Date.now()}`,
              itemId: taskId,
              status: nextStatus,
              reason,
              enqueuedAt: Date.now(),
            });
            return;
          }
          if (res.ok) {
            setTaskSyncState(taskId, 'saved');
            return;
          }
          if (res.errorCode === 'QUOTA_EXCEEDED') setQuotaExhausted(true);
          setTaskSyncState(taskId, 'failed', res.errorMessage || 'Gagal memperbarui status.');
        });
      } else if (canSyncNow) {
        startItemWatchdog(`task:${taskId}`, () =>
          setTaskSyncState(taskId, 'failed', 'Waktu sinkronisasi habis'),
        );
        runFirestoreSync(
          async () => {
            await updateFirestoreTask(taskId, {status: nextStatus, reason});
            await updateFirestoreWorkerStatus(
              task.workerId,
              nextWorkerStatus,
              nextWorkerReason,
            );
            clearItemWatchdog(`task:${taskId}`);
            setTaskSyncState(taskId, 'saved');
          },
          {
            onFail: (msg) => {
              clearItemWatchdog(`task:${taskId}`);
              setTaskSyncState(taskId, 'failed', msg);
            },
          },
        );
      } else if (userUidRef.current) {
        pushOfflineJob({
          id: makeId('job'),
          kind: 'task_transition',
          idempotencyKey: `tr-${taskId}-${nextStatus}-${Date.now()}`,
          itemId: taskId,
          status: nextStatus,
          reason,
          enqueuedAt: Date.now(),
        });
      }
      return {ok: true, message: `Status tugas diubah ke ${nextStatus}.`};
    },
    [
      state.tasks,
      state.workers,
      backendStatus,
      runFirestoreSync,
      startItemWatchdog,
      clearItemWatchdog,
      setTaskSyncState,
      pushOfflineJob,
    ],
  );

  const handleQcReview = useCallback(
    (data: {
      taskId: string;
      qcWorkerId: string;
      decision: 'lolos' | 'ditolak';
      evidence: string;
    }) => {
      const task = state.tasks.find((t) => t.id === data.taskId);
      const reviewer = state.workers.find((w) => w.id === data.qcWorkerId);
      if (!task || !reviewer) {
        return {ok: false, message: 'Tugas atau worker QC tidak ditemukan.'};
      }
      if (reviewer.id === task.workerId) {
        return {
          ok: false,
          message: `Ditolak: produsen (${task.workerName}) tidak boleh meloloskan hasil sendiri. Pilih worker QC terpisah.`,
        };
      }
      if (data.decision === 'lolos' && !data.evidence.trim()) {
        return {
          ok: false,
          message: 'Ditolak: handoff produksi wajib menyertakan bukti QC sebelum lolos.',
        };
      }

      const now = new Date().toISOString();
      const targetStatus: TaskStatus = data.decision === 'lolos' ? 'completed' : 'failed';
      const note =
        data.decision === 'lolos'
          ? `QC lolos oleh ${reviewer.name}. Bukti: ${data.evidence.trim()}`
          : `QC ditolak oleh ${reviewer.name}. Catatan: ${data.evidence.trim() || 'Perlu revisi.'}`;

      setState((prev) => ({
        ...prev,
        tasks: prev.tasks.map((t) =>
          t.id === task.id
            ? {
                ...t,
                qcStatus: data.decision,
                qcWorkerId: reviewer.id,
                qcWorkerName: reviewer.name,
                qcEvidence: data.evidence.trim(),
                qcNote: note,
                reason: note,
                updatedAt: now,
                transitions: [
                  ...t.transitions,
                  {
                    at: now,
                    from: t.status,
                    to: targetStatus,
                    reason: note,
                  },
                ],
                status: targetStatus,
              }
            : t,
        ),
      }));
      const useBackendRest = Boolean(
        backendStatus === 'connected' && userUidRef.current && navigator.onLine,
      );
      if (useBackendRest) {
        void patchBackendTask(task.id, {
          status: targetStatus,
          qcStatus: data.decision,
          qcWorkerId: reviewer.id,
          qcEvidence: data.evidence.trim(),
          reason: note,
        }).then((res) => {
          if (!res.reachable) {
            setBackendStatus('offline');
            setBackendStorageLabel('Mode lokal (backend tidak terhubung)');
            return;
          }
          if (res.ok) {
            setTaskSyncState(task.id, 'saved');
          } else if (res.errorCode === 'QUOTA_EXCEEDED') {
            setQuotaExhausted(true);
          }
        });
        runFirestoreSync(async (uid) => {
          await appendFirestoreAudit(uid, {
            kind: 'qc',
            input: task.title,
            decision: data.decision === 'lolos' ? 'ALLOW' : 'DENY',
            tier: task.tier,
            reasonCode: data.decision === 'lolos' ? 'QC_PASS' : 'QC_REJECT',
            reason: note,
          });
        });
      } else {
        runFirestoreSync(async (uid) => {
          await updateFirestoreTask(task.id, {
            status: targetStatus,
            qcStatus: data.decision,
            qcWorkerId: reviewer.id,
            qcWorkerName: reviewer.name,
            qcEvidence: data.evidence.trim(),
            qcNote: note,
            reason: note,
          });
          await appendFirestoreAudit(uid, {
            kind: 'qc',
            input: task.title,
            decision: data.decision === 'lolos' ? 'ALLOW' : 'DENY',
            tier: task.tier,
            reasonCode: data.decision === 'lolos' ? 'QC_PASS' : 'QC_REJECT',
            reason: note,
          });
        });
      }
      showToast(data.decision === 'lolos' ? 'Handoff QC lolos.' : 'Handoff QC ditolak.');
      return {ok: true, message: note};
    },
    [state.tasks, state.workers, showToast, backendStatus, runFirestoreSync, setTaskSyncState],
  );

  const handleDeleteTask = useCallback(
    (taskId: string) => {
      setState((prev) => ({
        ...prev,
        tasks: prev.tasks.filter((t) => t.id !== taskId),
      }));
      if (backendStatus === 'connected' && userUidRef.current && navigator.onLine) {
        void deleteBackendTask(taskId).then((res) => {
          if (!res.reachable) {
            setBackendStatus('offline');
            setBackendStorageLabel('Mode lokal (backend tidak terhubung)');
            pushOfflineJob({
              id: makeId('job'),
              kind: 'task_soft_delete',
              idempotencyKey: `del-${taskId}`,
              itemId: taskId,
              enqueuedAt: Date.now(),
            });
          } else if (res.errorCode === 'QUOTA_EXCEEDED') {
            setQuotaExhausted(true);
          }
        });
      } else if (userUidRef.current && probeVerifiedRef.current && navigator.onLine) {
        runFirestoreSync(() => softDeleteFirestoreTask(taskId));
      } else if (userUidRef.current) {
        pushOfflineJob({
          id: makeId('job'),
          kind: 'task_soft_delete',
          idempotencyKey: `del-${taskId}`,
          itemId: taskId,
          enqueuedAt: Date.now(),
        });
      }
      showToast('Tugas diarsipkan (soft-delete).');
    },
    [backendStatus, showToast, runFirestoreSync, pushOfflineJob],
  );

  const handleRetryTaskSync = useCallback(
    (taskId: string) => {
      const task = state.tasks.find((t) => t.id === taskId);
      const uid = userUidRef.current;
      if (!task) return;
      if (!uid) {
        showToast('Masuk Google terlebih dahulu untuk menyinkronkan tugas.');
        return;
      }
      if (!probeVerifiedRef.current || !navigator.onLine) {
        pushOfflineJob({
          id: makeId('job'),
          kind: 'task_create',
          idempotencyKey: task.idempotencyKey || `idem-${task.id}`,
          itemId: task.id,
          task,
          enqueuedAt: Date.now(),
        });
        setTaskSyncState(task.id, 'pending');
        showToast('Masuk antrean — akan terkirim saat online kembali.');
        return;
      }
      setTaskSyncState(task.id, 'syncing');
      runFirestoreSync(
        async (ownerUid) => {
          await createFirestoreTask(ownerUid, task);
          setTaskSyncState(task.id, 'saved');
          showToast('Tugas berhasil disinkronkan.');
        },
        {onFail: (msg) => setTaskSyncState(task.id, 'failed', msg)},
      );
    },
    [state.tasks, showToast, pushOfflineJob, setTaskSyncState, runFirestoreSync],
  );

  const handleRetryMessageSync = useCallback(
    (sessionId: string, messageId: string) => {
      const session = state.sessions.find((s) => s.id === sessionId);
      const message = session?.messages.find((m) => m.id === messageId);
      const uid = userUidRef.current;
      if (!session || !message) return;
      if (!uid) {
        showToast('Masuk Google terlebih dahulu untuk menyinkronkan pesan.');
        return;
      }
      if (!probeVerifiedRef.current || !navigator.onLine) {
        pushOfflineJob({
          id: makeId('job'),
          kind: 'chat_message',
          idempotencyKey: `msg-${messageId}`,
          itemId: messageId,
          session,
          message,
          enqueuedAt: Date.now(),
        });
        setMessageSyncState(sessionId, messageId, 'pending');
        showToast('Pesan masuk antrean online.');
        return;
      }
      setMessageSyncState(sessionId, messageId, 'syncing');
      runFirestoreSync(
        async (ownerUid) => {
          await upsertFirestoreChat(ownerUid, session);
          await appendFirestoreChatMessage(ownerUid, sessionId, message);
          setMessageSyncState(sessionId, messageId, 'saved');
        },
        {onFail: (msg) => setMessageSyncState(sessionId, messageId, 'failed', msg)},
      );
    },
    [state.sessions, showToast, pushOfflineJob, setMessageSyncState, runFirestoreSync],
  );

  // MCP Plugin handlers
  const handleTogglePlugin = useCallback(
    (id: string) => {
      setState((prev) => ({
        ...prev,
        plugins: prev.plugins.map((p) => {
          if (p.id !== id) return p;
          const nextEnabled = !p.enabled;
          return {
            ...p,
            enabled: nextEnabled,
            lastProbeNote: nextEnabled
              ? 'Aktif lokal (konfigurasi klien) — NOT VERIFIED · layanan terpisah di VPS, belum terhubung.'
              : 'Nonaktif lokal — probe dilewati.',
          };
        }),
      }));
      showToast('Preferensi Plugin MCP tersimpan lokal.');
    },
    [showToast],
  );

  const handleProbePlugin = useCallback(
    (id: string) => {
      const now = new Date().toISOString();
      setState((prev) => ({
        ...prev,
        plugins: prev.plugins.map((p) =>
          p.id !== id
            ? p
            : {
                ...p,
                lastProbeAt: now,
                lastProbeNote: p.enabled
                  ? 'Probe lokal selesai: tidak ada endpoint VPS terhubung — status tetap NOT VERIFIED.'
                  : 'Plugin nonaktif lokal — status tetap NOT VERIFIED tanpa VPS.',
              },
        ),
      }));
      showToast('Probe lokal dicatat — status tetap NOT VERIFIED.');
    },
    [showToast],
  );

  const handleToggleSkill = useCallback(
    (id: string) => {
      setState((prev) => ({
        ...prev,
        skills: prev.skills.map((s) =>
          s.id === id ? {...s, enabled: !s.enabled} : s,
        ),
      }));
      showToast('Preferensi skill tersimpan lokal.');
    },
    [showToast],
  );

  const handleUseTemplate = useCallback(
    (tpl: TemplateItem) => {
      const nonce = Date.now();
      if (tpl.category === 'Worker') {
        setPrefill({
          target: 'worker',
          text: tpl.payload,
          workerName: tpl.meta?.workerName,
          workerRole: tpl.meta?.workerRole,
          nonce,
        });
        setActiveView('worker');
        showToast('Form Worker diisi dari template.');
        return;
      }
      if (tpl.category === 'Jadwal') {
        setPrefill({
          target: 'terjadwal',
          text: tpl.payload,
          scheduleTarget: tpl.meta?.scheduleTarget,
          recurrence: tpl.meta?.recurrence,
          nonce,
        });
        setActiveView('terjadwal');
        showToast('Form Jadwal diisi dari template.');
        return;
      }
      if (tpl.category === 'Proyek') {
        setPrefill({
          target: 'proyek',
          text: tpl.payload,
          projectName: tpl.meta?.projectName,
          nonce,
        });
        setActiveView('proyek');
        showToast('Form Proyek diisi dari template.');
        return;
      }
      setPrefill({target: 'chat', text: tpl.payload, nonce});
      setActiveView('chat');
      showToast('Composer diisi dari template.');
    },
    [showToast],
  );

  const handleCreateProject = useCallback(
    (data: {name: string; instructions: string}) => {
      const now = new Date().toISOString();
      const id = makeId('proj');
      const newProj = {
        id,
        name: data.name,
        instructions: data.instructions,
        createdAt: now,
        sources: [],
        queries: [],
      };
      setState((prev) => ({
        ...prev,
        projects: [newProj, ...prev.projects],
        activeProjectId: id,
      }));
      runFirestoreSync((uid) => upsertFirestoreProject(uid, newProj));
      showToast(
        firestoreStatusRef.current === 'connected'
          ? `Proyek "${data.name}" disimpan ke Firestore.`
          : `Proyek "${data.name}" tersimpan lokal.`,
      );
    },
    [showToast, runFirestoreSync],
  );

  const handleAddSource = useCallback(
    (projectId: string, data: {title: string; content: string}) => {
      const now = new Date().toISOString();
      setState((prev) => ({
        ...prev,
        projects: prev.projects.map((p) =>
          p.id === projectId
            ? {
                ...p,
                sources: [{id: makeId('src'), title: data.title, content: data.content, addedAt: now}, ...p.sources],
              }
            : p,
        ),
      }));
      showToast('Sumber proyek tersimpan lokal.');
    },
    [showToast],
  );

  const handleDeleteSource = useCallback((projectId: string, sourceId: string) => {
    setState((prev) => ({
      ...prev,
      projects: prev.projects.map((p) =>
        p.id === projectId ? {...p, sources: p.sources.filter((s) => s.id !== sourceId)} : p,
      ),
    }));
  }, []);

  const handleQueryProject = useCallback((projectId: string, question: string) => {
    const now = new Date().toISOString();
    setState((prev) => ({
      ...prev,
      projects: prev.projects.map((p) => {
        if (p.id !== projectId) return p;
        const result = queryProjectSources(question, p.sources);
        return {
          ...p,
          queries: [
            {id: makeId('pq'), question, answer: result.answer, citedSources: result.citedSources, timestamp: now},
            ...p.queries,
          ],
        };
      }),
    }));
  }, []);

  const handleCreateProjectAgent = useCallback(
    (data: {
      projectId: string;
      name: string;
      charter: string;
      permission: 'Baca saja' | 'Tulis lokal';
    }) => {
      const name = data.name.trim();
      const charter = data.charter.trim();
      if (!name || !charter) {
        return {ok: false, message: 'Nama dan charter Agent AI proyek wajib diisi.'};
      }
      const now = new Date().toISOString();
      setState((prev) => ({
        ...prev,
        workers: [
          ...prev.workers,
          {
            id: makeId('worker-proj'),
            name,
            role: 'Agent AI Proyek',
            charter,
            status: 'siap',
            statusReason: `Agent proyek (${data.permission}) — terikat pada proyek lokal.`,
            isProjectAgent: true,
            projectId: data.projectId,
            permission: data.permission,
            createdAt: now,
          },
        ],
      }));
      showToast(`Agent AI proyek "${name}" ditambahkan.`);
      return {ok: true, message: `Agent AI proyek "${name}" (${data.permission}) ditambahkan.`};
    },
    [showToast],
  );

  const handleCreateSchedule = useCallback(
    (data: Omit<ScheduleItem, 'id' | 'status' | 'createdAt'>) => {
      const now = new Date().toISOString();
      const newSched: ScheduleItem = {
        ...data,
        id: makeId('sched'),
        status: data.active ? 'aktif' : 'jeda',
        createdAt: now,
        lastRunNote: 'Belum dijalankan.',
      };
      setState((prev) => ({
        ...prev,
        schedules: [newSched, ...prev.schedules],
      }));
      runFirestoreSync((uid) => upsertFirestoreSchedule(uid, newSched));
      showToast(
        firestoreStatusRef.current === 'connected'
          ? 'Jadwal disimpan ke Firestore.'
          : 'Jadwal lokal tersimpan.',
      );
    },
    [showToast, runFirestoreSync],
  );

  const handleToggleSchedule = useCallback(
    (id: string) => {
      const current = state.schedules.find((s) => s.id === id);
      const updated = current
        ? {
            ...current,
            active: !current.active,
            status: (!current.active ? 'aktif' : 'jeda') as ScheduleItem['status'],
          }
        : null;
      setState((prev) => ({
        ...prev,
        schedules: prev.schedules.map((s) =>
          s.id !== id ? s : {...s, active: !s.active, status: !s.active ? 'aktif' : 'jeda'},
        ),
      }));
      if (updated) {
        runFirestoreSync((uid) => upsertFirestoreSchedule(uid, updated));
      }
    },
    [state.schedules, runFirestoreSync],
  );

  const handleDeleteSchedule = useCallback(
    (id: string) => {
      setState((prev) => ({
        ...prev,
        schedules: prev.schedules.filter((s) => s.id !== id),
      }));
      showToast('Jadwal dihapus.');
    },
    [showToast],
  );

  const handleRunScheduleNow = useCallback(
    (id: string) => {
      const sched = state.schedules.find((s) => s.id === id);
      if (!sched) return;
      const now = new Date().toISOString();
      const commandToSend =
        sched.target === 'Orchestrator'
          ? sched.command
          : `tugaskan ${sched.target}: ${sched.command}`;
      handleSendMessage({text: commandToSend, mentions: [], attachments: []});
      setState((prev) => ({
        ...prev,
        schedules: prev.schedules.map((s) =>
          s.id === id
            ? {
                ...s,
                status: s.recurrence === 'sekali' ? 'dijalankan' : s.active ? 'aktif' : 'jeda',
                active: s.recurrence === 'sekali' ? false : s.active,
                lastRunAt: now,
                lastRunNote: `Terakhir dijalankan lokal (${new Date(now).toLocaleTimeString('id-ID', {timeZone: 'Asia/Jakarta'})} WIB).`,
              }
            : s,
        ),
      }));
    },
    [state.schedules, handleSendMessage],
  );

  // Foreground local scheduler check (runs only while app is open)
  useEffect(() => {
    const timer = window.setInterval(() => {
      const now = new Date();
      setState((prev) => {
        let changed = false;
        const nextSchedules = prev.schedules.map((s) => {
          if (!s.active || s.status === 'dijalankan') return s;
          const next = computeNextRun(s, now);
          if (!next) return s;
          const diffMs = now.getTime() - next.getTime();
          if (s.recurrence === 'sekali' && diffMs >= 0 && diffMs < 60000) {
            changed = true;
            return {
              ...s,
              active: false,
              status: 'dijalankan' as const,
              lastRunAt: now.toISOString(),
              lastRunNote: 'Jatuh tempo saat aplikasi terbuka (dieksekusi lokal).',
            };
          }
          return s;
        });
        return changed ? {...prev, schedules: nextSchedules} : prev;
      });
    }, 30000);
    return () => window.clearInterval(timer);
  }, []);

  // Clear all chat history with 5s Undo toast
  const handleClearChatHistory = useCallback(() => {
    const snapshot = {
      sessions: state.sessions,
      activeSessionId: state.activeSessionId,
      drafts: state.drafts,
    };
    const now = new Date().toISOString();
    const fresh: ChatSession = {
      id: makeId('session'),
      title: 'Orchestrator Utama',
      createdAt: now,
      updatedAt: now,
      messages: [
        {
          id: makeId('msg'),
          role: 'assistant',
          timestamp: now,
          summary: 'Riwayat chat lokal dibersihkan. Sesi baru siap dipakai.',
          content: 'Kirim perintah atau pilih kartu saran untuk memulai kembali.',
          sourceNote: HONEST_LABELS.localReplySource,
        },
      ],
    };
    setState((prev) => ({
      ...prev,
      sessions: [fresh],
      activeSessionId: fresh.id,
      drafts: {},
    }));
    showToast('Semua riwayat chat lokal dihapus.', {
      durationMs: 5000,
      undoLabel: 'Urungkan',
      onUndo: () => {
        setState((prev) => ({
          ...prev,
          sessions: snapshot.sessions,
          activeSessionId: snapshot.activeSessionId,
          drafts: snapshot.drafts,
        }));
        setToast(null);
      },
    });
  }, [state.sessions, state.activeSessionId, state.drafts, showToast]);

  const handleChangeTextSize = useCallback(
    (textSize: TextSizeSetting) => {
      setState((prev) => ({...prev, settings: {...prev.settings, textSize}}));
      showToast('Ukuran teks diperbarui.');
    },
    [showToast],
  );

  const handleChangeDensity = useCallback(
    (density: DensitySetting) => {
      setState((prev) => ({...prev, settings: {...prev.settings, density}}));
      showToast('Kepadatan tampilan diperbarui.');
    },
    [showToast],
  );

  const handleChangePanelDefaultOpen = useCallback(
    (panelDefaultOpen: PanelDefaultSetting) => {
      setState((prev) => ({...prev, settings: {...prev.settings, panelDefaultOpen}}));
      setRightPanelOpen(panelDefaultOpen === 'open');
      showToast(
        panelDefaultOpen === 'open'
          ? 'Panel kerja default diatur Terbuka.'
          : 'Panel kerja default diatur Tertutup.',
      );
    },
    [showToast],
  );

  const handleChangeMotion = useCallback(
    (motion: MotionSetting) => {
      setState((prev) => ({...prev, settings: {...prev.settings, motion}}));
      showToast('Preferensi gerak diperbarui.');
    },
    [showToast],
  );

  const handleChangeReasoningMode = useCallback((reasoningMode: ReasoningModeId) => {
    setState((prev) => ({...prev, settings: {...prev.settings, reasoningMode}}));
  }, []);

  const handleChangeFlowMode = useCallback(
    (flowMode: FlowMode) => {
      setState((prev) => ({...prev, settings: {...prev.settings, flowMode}}));
      showToast(
        flowMode === 'mode-flow'
          ? 'Preferensi Mode Flow disimpan (NOT VERIFIED).'
          : 'Mode Lokal (Rp0) aktif.',
      );
    },
    [showToast],
  );

  const mobileNavItems: {
    id: NavView;
    label: string;
    icon: React.ComponentType<{className?: string; strokeWidth?: number}>;
    activeMatch: NavView[];
  }[] = [
    {id: 'chat', label: 'Beranda', icon: Home, activeMatch: ['chat']},
    {id: 'worker', label: 'Worker', icon: Bot, activeMatch: ['worker']},
    {id: 'template', label: 'Pustaka', icon: BookOpen, activeMatch: ['template', 'proyek', 'skill']},
    {id: 'menu', label: 'Menu', icon: LayoutGrid, activeMatch: ['menu', 'dashboard', 'mcp', 'mode-flow', 'terjadwal']},
  ];

  const backendDisplayMode = resolveBackendDisplayMode({
    isOnline,
    probeVerified: Boolean(probeInfo?.verified),
    isSyncing: activeSyncCount > 0,
    backendStatus,
    firestoreStatus,
  });

  return (
    <div className="flex h-dvh w-full overflow-hidden bg-rusa-bg text-white">
      <Sidebar
        activeView={activeView}
        onNavigate={setActiveView}
        sessions={state.sessions}
        activeSessionId={state.activeSessionId}
        onSelectSession={(id) =>
          setState((prev) => ({...prev, activeSessionId: id}))
        }
        onNewSession={handleNewSession}
        onDeleteSession={handleDeleteSession}
        onOpenCommandPalette={() => {
          lastFocusRef.current = document.activeElement as HTMLElement | null;
          setPaletteOpen(true);
        }}
        workers={state.workers}
        onSelectWorkerView={() => setActiveView('worker')}
        plugins={state.plugins}
        flowMode={state.settings.flowMode}
        backendDisplayMode={backendDisplayMode}
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => {
          setMobileSidebarOpen(false);
          requestAnimationFrame(() => mobileMenuBtnRef.current?.focus());
        }}
      />

      <div className="flex min-w-0 flex-1 flex-col bg-rusa-bg">
        {/* Slim 56px header: clean title left, clear "Panel kerja" button right */}
        <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-rusa-line bg-rusa-bg px-4 md:px-6">
          <div className="flex min-w-0 items-center gap-2">
            <button
              ref={mobileMenuBtnRef}
              type="button"
              onClick={() => setMobileSidebarOpen(true)}
              aria-label="Buka navigasi RusaAi"
              title="Buka navigasi"
              className="md:hidden flex h-12 w-12 shrink-0 items-center justify-center rounded-[12px] text-rusa-text-2 hover:bg-rusa-surface hover:text-white rusa-press rusa-transition"
            >
              <MenuIcon className="h-5 w-5" strokeWidth={1.75} />
            </button>
            <div className="min-w-0 truncate text-[15px] font-semibold leading-[1.3] text-white">
              {VIEW_TITLES[activeView]}
            </div>
          </div>

          <button
            ref={panelToggleBtnRef}
            type="button"
            onClick={() => setRightPanelOpen((v) => !v)}
            aria-label={rightPanelOpen ? 'Tutup Panel kerja' : 'Buka Panel kerja'}
            aria-expanded={rightPanelOpen}
            title="Buka atau tutup Panel kerja (Esc)"
            className={`flex h-12 md:h-11 shrink-0 items-center justify-center gap-2 rounded-[12px] border px-3 text-[13.5px] font-medium whitespace-nowrap rusa-press rusa-transition ${
              rightPanelOpen
                ? 'border-rusa-accent bg-rusa-surface-2 text-white'
                : 'border-rusa-line bg-rusa-surface text-white hover:bg-rusa-surface-2'
            }`}
          >
            <PanelRight className="h-5 w-5 shrink-0" strokeWidth={1.75} />
            <span>Panel kerja</span>
          </button>
        </header>

        {/* Label jujur mode Authenticator: lokal, data Firestore lama terkunci */}
        {totpAuthenticated && !userUid && (
          <div
            role="status"
            className="flex shrink-0 items-center justify-between gap-3 border-b border-rusa-line bg-rusa-surface px-4 md:px-6 py-2 text-[13px] text-rusa-text-2"
          >
            <span className="min-w-0">
              Mode Authenticator — data lokal di perangkat ini. Data Firestore
              lama tidak terbuka di mode ini.
            </span>
            <button
              type="button"
              onClick={() => void handleTotpLogout()}
              className="inline-flex min-h-[44px] shrink-0 items-center rounded-[12px] border border-rusa-line bg-rusa-surface-2 px-3 text-[12px] font-medium text-white hover:bg-rusa-surface-3 rusa-press"
            >
              Keluar
            </button>
          </div>
        )}

        {/* Subtle toast banner with optional 5-second Undo button */}
        {toast && (
          <div
            role="status"
            aria-live="polite"
            className="flex shrink-0 items-center justify-between gap-3 border-b border-rusa-line bg-rusa-surface-2 px-4 md:px-6 py-2 text-[13.5px] text-white"
          >
            <span className="min-w-0 truncate">{toast.message}</span>
            {toast.onUndo && toast.undoLabel && (
              <button
                type="button"
                onClick={toast.onUndo}
                className="inline-flex min-h-[48px] md:min-h-[44px] shrink-0 items-center gap-1 rounded-[12px] border border-rusa-accent bg-rusa-surface-3 px-3 text-[12px] font-medium text-rusa-accent hover:opacity-90 rusa-press"
              >
                <Undo2 className="h-4 w-4" strokeWidth={1.75} />
                <span>{toast.undoLabel}</span>
              </button>
            )}
          </div>
        )}

        <main className="min-h-0 flex-1 overflow-hidden">
          <div key={activeView} className="h-full w-full rusa-view-enter">
            {activeView === 'chat' && (
              <ChatView
                session={activeSession}
                draft={activeDraft}
                onChangeDraft={handleChangeDraft}
                draftSavedAt={draftSavedAt}
                isProcessing={isProcessing}
                workers={state.workers}
                plugins={state.plugins}
                skills={state.skills}
                reasoningMode={state.settings.reasoningMode}
                onChangeReasoningMode={handleChangeReasoningMode}
                onSendMessage={handleSendMessage}
                onRetryMessageSync={handleRetryMessageSync}
                prefill={prefill}
                onConsumePrefill={() => setPrefill(null)}
                onOpenMcpPage={() => setActiveView('mcp')}
                onOpenRightTasks={() => {
                  setRightPanelTab('tugas');
                  setRightPanelOpen(true);
                }}
                onNotify={(msg) => showToast(msg)}
              />
            )}

            {activeView === 'worker' && (
              <WorkerView
                workers={state.workers}
                tasks={state.tasks}
                backendDisplayMode={backendDisplayMode}
                backendStorageLabel={backendStorageLabel}
                pendingQueueCount={offlineQueue.length}
                onRetryTaskSync={handleRetryTaskSync}
                onCreateWorker={handleCreateWorker}
                onAssignTask={handleAssignTask}
                onTransitionTask={handleTransitionTask}
                onUpdateWorkerStatus={handleUpdateWorkerStatus}
                onQcReview={handleQcReview}
                onDeleteTask={handleDeleteTask}
                prefill={prefill}
                onConsumePrefill={() => setPrefill(null)}
              />
            )}

            {activeView === 'dashboard' && (
              <DashboardView
                plugins={state.plugins}
                flowMode={state.settings.flowMode}
                workerCount={state.workers.length}
                activeWorkerCount={activeWorkerCount}
                taskCount={state.tasks.length}
                backendDisplayMode={backendDisplayMode}
                backendStorageLabel={backendStorageLabel}
                authUiState={authUiState}
                authError={authError}
                userDisplayName={userDisplayName}
                userEmail={userEmail}
                probeInfo={probeInfo}
                pendingQueueCount={offlineQueue.length}
                quotaExhausted={quotaExhausted}
                onSignInGoogle={() => {
                  void handleSignInGoogle();
                }}
                onSignOutGoogle={() => {
                  void handleSignOutGoogle();
                }}
                onRunProbe={handleRunProbe}
                onLogAudit={handleLogAudit}
                onRefreshBackend={() => {
                  void refreshBackend(true);
                }}
                onNavigate={setActiveView}
              />
            )}

            {activeView === 'mcp' && (
              <McpView
                plugins={state.plugins}
                onTogglePlugin={handleTogglePlugin}
                onProbePlugin={handleProbePlugin}
              />
            )}

            {activeView === 'skill' && (
              <SkillView
                skills={state.skills}
                onToggleSkill={handleToggleSkill}
              />
            )}

            {activeView === 'mode-flow' && (
              <ModeFlowView
                flowMode={state.settings.flowMode}
                onChangeFlowMode={handleChangeFlowMode}
              />
            )}

            {activeView === 'template' && (
              <TemplateView onUseTemplate={handleUseTemplate} />
            )}

            {activeView === 'proyek' && (
              <ProjectView
                projects={state.projects}
                activeProjectId={state.activeProjectId}
                workers={state.workers}
                onSelectProject={(id) =>
                  setState((prev) => ({...prev, activeProjectId: id}))
                }
                onCreateProject={handleCreateProject}
                onAddSource={handleAddSource}
                onDeleteSource={handleDeleteSource}
                onQueryProject={handleQueryProject}
                onCreateProjectAgent={handleCreateProjectAgent}
                prefill={prefill}
                onConsumePrefill={() => setPrefill(null)}
              />
            )}

            {activeView === 'terjadwal' && (
              <ScheduleView
                schedules={state.schedules}
                workers={state.workers}
                onCreateSchedule={handleCreateSchedule}
                onToggleSchedule={handleToggleSchedule}
                onDeleteSchedule={handleDeleteSchedule}
                onRunScheduleNow={handleRunScheduleNow}
                prefill={prefill}
                onConsumePrefill={() => setPrefill(null)}
              />
            )}

            {activeView === 'menu' && (
              <MenuView
                onNavigate={setActiveView}
                backendDisplayMode={backendDisplayMode}
                authUiState={authUiState}
                authError={authError}
                userDisplayName={userDisplayName}
                userEmail={userEmail}
                onSignInGoogle={() => {
                  void handleSignInGoogle();
                }}
                onSignOutGoogle={() => {
                  void handleSignOutGoogle();
                }}
                textSize={state.settings.textSize}
                onChangeTextSize={handleChangeTextSize}
                density={state.settings.density}
                onChangeDensity={handleChangeDensity}
                panelDefaultOpen={state.settings.panelDefaultOpen}
                onChangePanelDefaultOpen={handleChangePanelDefaultOpen}
                motion={state.settings.motion}
                onChangeMotion={handleChangeMotion}
                onClearChatHistory={handleClearChatHistory}
                sessionCount={state.sessions.length}
              />
            )}
          </div>
        </main>

        {/* Mobile bottom navigation (< 768px): labeled, >= 48px touch targets + safe-area */}
        <nav
          aria-label="Navigasi bawah mobile"
          className="md:hidden grid shrink-0 grid-cols-4 border-t border-rusa-line bg-rusa-surface-3 px-2 pt-2 pb-[calc(8px+env(safe-area-inset-bottom))]"
        >
          {mobileNavItems.map((item) => {
            const Icon = item.icon;
            const active = item.activeMatch.includes(activeView);
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveView(item.id)}
                aria-current={active ? 'page' : undefined}
                className="flex min-h-[48px] min-w-[48px] flex-col items-center justify-center gap-1 px-1 text-[12px] rusa-press rusa-transition"
              >
                <span
                  className={`flex h-7 w-12 items-center justify-center rounded-[999px] rusa-transition ${
                    active
                      ? 'bg-rusa-surface-2 text-rusa-accent'
                      : 'text-rusa-text-2'
                  }`}
                >
                  <Icon className="h-5 w-5" strokeWidth={1.75} />
                </span>
                <span
                  className={`leading-none whitespace-nowrap ${
                    active ? 'font-medium text-white' : 'text-rusa-text-2'
                  }`}
                >
                  {item.label}
                </span>
              </button>
            );
          })}
        </nav>
      </div>

      <RightPanel
        open={rightPanelOpen}
        onClose={() => {
          setRightPanelOpen(false);
          requestAnimationFrame(() => panelToggleBtnRef.current?.focus());
        }}
        activeTab={rightPanelTab}
        onChangeTab={setRightPanelTab}
        tasks={state.tasks}
        activeProject={activeProject}
        plugins={state.plugins}
        flowMode={state.settings.flowMode}
        backendDisplayMode={backendDisplayMode}
        backendStorageLabel={backendStorageLabel}
        onRetryTaskSync={handleRetryTaskSync}
        onNavigate={setActiveView}
      />

      <CommandPalette
        open={paletteOpen}
        onClose={() => {
          setPaletteOpen(false);
          requestAnimationFrame(() => lastFocusRef.current?.focus());
        }}
        sessions={state.sessions}
        onNavigate={setActiveView}
        onSelectSession={(id) =>
          setState((prev) => ({...prev, activeSessionId: id}))
        }
        onNewSession={handleNewSession}
        onTogglePanel={() => setRightPanelOpen((v) => !v)}
      />
    </div>
  );
}
