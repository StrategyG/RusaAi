import React, {useState} from 'react';
import {Activity, ArrowRight, ChevronDown, Shield} from 'lucide-react';
import type {
  FlowMode,
  McpPlugin,
  NavView,
  PolicyResult,
  RoutingResult,
} from '../types/rusa';
import {evaluatePolicy, HONEST_LABELS, routeTask} from '../lib/engine';
import {
  decideBackendRoute,
  evaluateBackendPolicy,
  getBackendChipLabel,
  type AuthUiState,
  type BackendDisplayMode,
} from '../lib/api';
import {StatusChip} from './StatusChip';

interface DashboardViewProps {
  plugins: McpPlugin[];
  flowMode: FlowMode;
  workerCount: number;
  activeWorkerCount: number;
  taskCount: number;
  backendDisplayMode: BackendDisplayMode;
  backendStorageLabel: string;
  authUiState: AuthUiState;
  authError: string | null;
  userDisplayName: string | null;
  userEmail: string | null;
  probeInfo: {
    verified: boolean;
    latencyMs?: number;
    errorMessage?: string;
    checkedAt?: string;
  } | null;
  pendingQueueCount: number;
  quotaExhausted: boolean;
  onSignInGoogle: () => void;
  onSignOutGoogle: () => void;
  onRunProbe: () => void;
  onLogAudit: (entry: {
    kind: 'routing' | 'policy';
    input: string;
    decision: 'ALLOW' | 'DENY';
    tier?: RoutingResult['tier'];
    reasonCode: string;
    reason: string;
  }) => void;
  onRefreshBackend: () => void;
  onNavigate: (view: NavView) => void;
}

const TOOL_OPTIONS = [
  {value: '', label: 'Tanpa tool spesifik'},
  {value: 'cek_health_lokal', label: 'cek_health_lokal'},
  {value: 'baca_file_env', label: 'baca .env'},
  {value: 'git_push_main', label: 'git push ke main'},
  {value: 'publikasi_prod', label: 'publikasi tanpa persetujuan'},
  {value: 'panggil_model_besar', label: 'panggil model besar'},
  {value: 'tulis_sumber_proyek', label: 'tulis sumber proyek lokal'},
];

export const DashboardView: React.FC<DashboardViewProps> = ({
  plugins,
  flowMode,
  workerCount,
  activeWorkerCount,
  taskCount,
  backendDisplayMode,
  backendStorageLabel,
  authUiState,
  authError,
  userDisplayName,
  userEmail,
  probeInfo,
  pendingQueueCount,
  quotaExhausted,
  onSignInGoogle,
  onSignOutGoogle,
  onRunProbe,
  onLogAudit,
  onRefreshBackend,
  onNavigate,
}) => {
  const [routeInput, setRouteInput] = useState('cek health komponen');
  const [routeTool, setRouteTool] = useState('');
  const [routeError, setRouteError] = useState<string | null>(null);
  const [routeSource, setRouteSource] = useState<'backend' | 'lokal'>('lokal');
  const [routeResult, setRouteResult] = useState<RoutingResult>(() =>
    routeTask('cek health komponen'),
  );

  const [policyAction, setPolicyAction] = useState('baca .env');
  const [policyError, setPolicyError] = useState<string | null>(null);
  const [policySource, setPolicySource] = useState<'backend' | 'lokal'>('lokal');
  const [policyResult, setPolicyResult] = useState<PolicyResult>(() =>
    evaluatePolicy('baca .env'),
  );

  const verity = plugins.find((p) => p.id === 'mcp-verity');
  const zeroCost = plugins.find((p) => p.id === 'mcp-zero-cost');

  const componentCards: {
    name: string;
    chip: string;
    tone: 'accent' | 'default';
    metric: string;
    detail: string;
    target: NavView;
  }[] = [
    {
      name: 'RusaAi lokal',
      chip: 'SIAP',
      tone: 'accent',
      metric: 'Rp0',
      detail: `${workerCount} worker · ${activeWorkerCount}/3 aktif · ${taskCount} tugas.`,
      target: 'chat',
    },
    {
      name: 'Verity MCP',
      chip: 'NOT VERIFIED',
      tone: 'default',
      metric: verity?.enabled ? 'Aktif lokal' : 'Nonaktif',
      detail: HONEST_LABELS.mcpRemote,
      target: 'mcp',
    },
    {
      name: 'Zero-Cost Studio MCP',
      chip: 'NOT VERIFIED',
      tone: 'default',
      metric: zeroCost?.enabled ? 'Aktif lokal' : 'Nonaktif',
      detail: HONEST_LABELS.mcpRemote,
      target: 'mcp',
    },
    {
      name: 'Model lokal',
      chip: 'SIAP',
      tone: 'accent',
      metric: 'T0–T4',
      detail: 'Routing dan policy deterministik nyata · bukan model bahasa.',
      target: 'skill',
    },
    {
      name: 'Mode Flow',
      chip: 'NOT VERIFIED',
      tone: 'default',
      metric: flowMode === 'mode-flow' ? 'Mode Flow' : 'Lokal',
      detail: HONEST_LABELS.modeFlow,
      target: 'mode-flow',
    },
    {
      name: 'Reasoning model besar',
      chip: 'BLOCKED',
      tone: 'default',
      metric: 'Terkunci',
      detail: HONEST_LABELS.bigModel,
      target: 'chat',
    },
  ];

  const runRouteDecision = async (input: string, tool: string) => {
    const res = await decideBackendRoute(input, tool);
    if (res.reachable && res.ok && res.data) {
      setRouteResult(res.data.routing);
      setRouteSource('backend');
      onLogAudit({
        kind: 'routing',
        input,
        decision: res.data.routing.decision,
        tier: res.data.routing.tier,
        reasonCode: res.data.routing.reasonCode,
        reason: res.data.routing.reason,
      });
      return;
    }
    const local = routeTask(input, tool);
    setRouteResult(local);
    setRouteSource('lokal');
    onLogAudit({
      kind: 'routing',
      input,
      decision: local.decision,
      tier: local.tier,
      reasonCode: local.reasonCode,
      reason: local.reason,
    });
  };

  const runPolicyEvaluation = async (action: string) => {
    const res = await evaluateBackendPolicy(action);
    if (res.reachable && res.ok && res.data) {
      setPolicyResult(res.data.policy);
      setPolicySource('backend');
      onLogAudit({
        kind: 'policy',
        input: action,
        decision: res.data.policy.decision,
        reasonCode: res.data.policy.reasonCode,
        reason: res.data.policy.reason,
      });
      return;
    }
    const local = evaluatePolicy(action);
    setPolicyResult(local);
    setPolicySource('lokal');
    onLogAudit({
      kind: 'policy',
      input: action,
      decision: local.decision,
      reasonCode: local.reasonCode,
      reason: local.reason,
    });
  };

  const handleDecideRoute = (e: React.FormEvent) => {
    e.preventDefault();
    if (!routeInput.trim()) {
      setRouteError('Mohon isi deskripsi tugas terlebih dahulu, contoh: cek health komponen.');
      return;
    }
    setRouteError(null);
    void runRouteDecision(routeInput, routeTool);
  };

  const handleEvaluatePolicy = (e: React.FormEvent) => {
    e.preventDefault();
    if (!policyAction.trim()) {
      setPolicyError('Mohon isi aksi atau nama tool, contoh: baca .env atau push ke main.');
      return;
    }
    setPolicyError(null);
    void runPolicyEvaluation(policyAction);
  };

  const backendChipLabel = getBackendChipLabel(backendDisplayMode);
  const backendChipActive = backendDisplayMode === 'permanent';

  return (
    <div className="h-full overflow-y-auto bg-rusa-bg px-4 md:px-6 py-6">
      <div className="mx-auto max-w-[960px] space-y-6">
        <header className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h1 className="text-[20px] font-semibold leading-[1.3] text-white">
              Dashboard
            </h1>
            <StatusChip
              label={backendChipLabel}
              tone={backendChipActive ? 'accent' : 'default'}
              dot={backendChipActive}
            />
          </div>
          <p className="max-w-[68ch] text-[15px] leading-[1.55] text-rusa-text-2">
            Ketuk kartu status untuk membuka layar terkait, atau uji routing dan policy di bawah.
          </p>
          {quotaExhausted && (
            <div
              role="alert"
              className="rounded-[12px] border border-rusa-accent bg-rusa-surface-2 px-4 py-3 text-[13.5px] leading-[1.55] text-white break-words"
            >
              Kuota gratis Firestore tercapai sementara. Data Anda tetap aman tersimpan di perangkat ini (lokal).
            </div>
          )}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-[12px] border border-rusa-line bg-rusa-surface-3 px-4 py-3 text-[12px] leading-[1.55] text-rusa-text-2">
            <div className="min-w-0 flex-1 space-y-1 break-words">
              {authUiState === 'signing-in' ? (
                <p>Sedang masuk dengan Google…</p>
              ) : authUiState === 'error' ? (
                <p className="text-rusa-accent">
                  {authError || 'Gagal masuk dengan Google. Mode lokal tetap aktif.'}
                </p>
              ) : authUiState === 'signed-in' && userEmail ? (
                <>
                  <p className="text-white">
                    Masuk sebagai{' '}
                    <span className="font-semibold">
                      {userDisplayName ? `${userDisplayName} (${userEmail})` : userEmail}
                    </span>
                  </p>
                  <p>
                    {backendDisplayMode === 'permanent'
                      ? `Probe tulis-baca Firestore lulus${probeInfo?.latencyMs ? ` (${probeInfo.latencyMs} ms)` : ''} — permanen di asia-southeast2 Jakarta (paket Spark).`
                      : backendDisplayMode === 'syncing'
                        ? 'Sedang memeriksa koneksi dan menyinkronkan ke Cloud Firestore…'
                        : backendDisplayMode === 'offline'
                          ? 'Offline — tersimpan lokal (fallback). Data akan disinkronkan saat online.'
                          : probeInfo?.errorMessage
                            ? `Probe Firestore belum lulus: ${probeInfo.errorMessage}`
                            : 'Cloud Firestore belum terverifikasi permanen — memakai penyimpanan pratinjau/lokal sebagai fallback.'}
                    {pendingQueueCount > 0
                      ? ` · ${pendingQueueCount} perubahan menunggu antrean online.`
                      : ''}
                  </p>
                </>
              ) : (
                <p>
                  Mode lokal aktif. Data hanya di perangkat ini (sementara).{' '}
                  {backendDisplayMode === 'preview' ? `${backendStorageLabel}.` : ''}
                </p>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              {authUiState === 'signed-in' && userEmail ? (
                <>
                  <button
                    type="button"
                    onClick={onRunProbe}
                    className="min-h-[48px] md:min-h-[44px] rounded-[12px] border border-rusa-accent bg-rusa-surface px-3 text-[12px] font-medium text-rusa-accent hover:bg-rusa-surface-2 rusa-press rusa-transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rusa-accent"
                  >
                    Uji probe permanen
                  </button>
                  <button
                    type="button"
                    onClick={onSignOutGoogle}
                    className="min-h-[48px] md:min-h-[44px] rounded-[12px] border border-rusa-line bg-rusa-surface px-3 text-[12px] font-medium text-white hover:bg-rusa-surface-2 rusa-press rusa-transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rusa-accent"
                  >
                    Keluar
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  onClick={onSignInGoogle}
                  disabled={authUiState === 'signing-in'}
                  className="min-h-[48px] md:min-h-[44px] rounded-[12px] bg-white px-3 text-[12px] font-semibold text-black hover:opacity-90 disabled:opacity-60 rusa-press rusa-transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rusa-accent"
                >
                  {authUiState === 'signing-in'
                    ? 'Sedang masuk…'
                    : authUiState === 'error'
                      ? 'Coba Lagi'
                      : 'Masuk Google'}
                </button>
              )}
              <button
                type="button"
                onClick={onRefreshBackend}
                className="min-h-[48px] md:min-h-[44px] rounded-[12px] border border-rusa-line bg-rusa-surface px-3 text-[12px] font-medium text-white hover:bg-rusa-surface-2 rusa-press rusa-transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rusa-accent"
              >
                Cek ulang
              </button>
            </div>
          </div>
        </header>

        {/* Clickable equal-height status cards */}
        <section
          aria-label="Status komponen"
          className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 items-stretch"
        >
          {componentCards.map((card) => (
            <button
              key={card.name}
              type="button"
              onClick={() => onNavigate(card.target)}
              className="flex h-full flex-col justify-between gap-3 rounded-[16px] border border-rusa-line bg-rusa-surface p-4 text-left hover:bg-rusa-surface-2 rusa-press rusa-transition"
            >
              <div className="flex w-full items-start justify-between gap-2">
                <span className="min-w-0 flex-1 break-words text-[15px] font-semibold leading-[1.3] text-white">
                  {card.name}
                </span>
                <StatusChip label={card.chip} tone={card.tone} dot={card.tone === 'accent'} className="shrink-0" />
              </div>
              <div className="w-full space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[20px] font-semibold leading-[1.3] text-white tabular-nums">
                    {card.metric}
                  </span>
                  <ArrowRight className="h-4 w-4 shrink-0 text-rusa-text-2" strokeWidth={1.75} />
                </div>
                <p className="break-words text-[13.5px] leading-[1.5] text-rusa-text-2">
                  {card.detail}
                </p>
              </div>
            </button>
          ))}
        </section>

        {/* Interactive routing & policy testers */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2 items-stretch">
          <section className="flex flex-col justify-between rounded-[16px] border border-rusa-line bg-rusa-surface p-5 space-y-4">
            <div className="space-y-4">
              <div className="flex items-center gap-2">
                <Activity className="h-5 w-5 text-rusa-accent" strokeWidth={1.75} />
                <h2 className="text-[15px] font-semibold text-white">
                  Uji routing interaktif
                </h2>
              </div>

              <form onSubmit={handleDecideRoute} noValidate className="space-y-4">
                <div className="space-y-2">
                  <label
                    htmlFor="route-input"
                    className="block text-[13.5px] font-semibold text-white"
                  >
                    Deskripsi tugas
                  </label>
                  <input
                    id="route-input"
                    value={routeInput}
                    onChange={(e) => {
                      setRouteInput(e.target.value);
                      if (routeError) setRouteError(null);
                    }}
                    aria-invalid={Boolean(routeError)}
                    placeholder="Contoh: analisis arsitektur routing keamanan"
                    className="h-12 md:h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[15px] text-white placeholder:text-rusa-text-2"
                  />
                  {routeError ? (
                    <p role="alert" className="text-[12px] text-rusa-accent">
                      {routeError}
                    </p>
                  ) : (
                    <p className="text-[12px] text-rusa-text-2">
                      Contoh: cek health komponen, tugaskan Produksi: audit.
                    </p>
                  )}
                </div>
                <div className="space-y-2">
                  <label
                    htmlFor="route-tool"
                    className="block text-[13.5px] font-semibold text-white"
                  >
                    Pilihan tool (opsional)
                  </label>
                  <select
                    id="route-tool"
                    value={routeTool}
                    onChange={(e) => setRouteTool(e.target.value)}
                    className="h-12 md:h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[13.5px] text-white"
                  >
                    {TOOL_OPTIONS.map((t) => (
                      <option key={t.value} value={t.value}>
                        {t.label}
                      </option>
                    ))}
                  </select>
                </div>
                <button
                  type="submit"
                  className="h-12 md:h-11 rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
                >
                  Putuskan rute
                </button>
              </form>
            </div>

            <div className="border-t border-rusa-line pt-4 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[20px] font-semibold text-white tabular-nums">
                  Tier {routeResult.tier}
                </span>
                <StatusChip
                  label={routeResult.decision}
                  tone={routeResult.decision === 'ALLOW' ? 'accent' : 'default'}
                />
              </div>
              <p className="text-[13.5px] leading-[1.55] text-rusa-text-2">
                {routeResult.reason}
              </p>
              <details className="group">
                <summary className="inline-flex min-h-[44px] cursor-pointer list-none items-center gap-1 text-[12px] font-medium text-rusa-accent">
                  <ChevronDown
                    className="h-4 w-4 transition-transform group-open:rotate-180"
                    strokeWidth={1.75}
                  />
                  <span>Lihat detail aturan</span>
                </summary>
                <div className="mt-2 space-y-1 text-[12px] text-rusa-text-2 tabular-nums">
                  <div>Sumber evaluasi: {routeSource === 'backend' ? 'Backend /api/routing/decide' : 'Mode lokal (fallback)'}</div>
                  <div>Target: {routeResult.target}</div>
                  <div>Kode policy: {routeResult.reasonCode}</div>
                  <div>Aturan cocok: {routeResult.ruleMatched}</div>
                </div>
              </details>
            </div>
          </section>

          <section className="flex flex-col justify-between rounded-[16px] border border-rusa-line bg-rusa-surface p-5 space-y-4">
            <div className="space-y-4">
              <div className="flex items-center gap-2">
                <Shield className="h-5 w-5 text-rusa-accent" strokeWidth={1.75} />
                <h2 className="text-[15px] font-semibold text-white">
                  Evaluasi policy interaktif
                </h2>
              </div>

              <form onSubmit={handleEvaluatePolicy} noValidate className="space-y-4">
                <div className="space-y-2">
                  <label
                    htmlFor="policy-input"
                    className="block text-[13.5px] font-semibold text-white"
                  >
                    Aksi atau nama tool
                  </label>
                  <input
                    id="policy-input"
                    value={policyAction}
                    onChange={(e) => {
                      setPolicyAction(e.target.value);
                      if (policyError) setPolicyError(null);
                    }}
                    aria-invalid={Boolean(policyError)}
                    placeholder="Contoh: push ke main atau baca .env"
                    className="h-12 md:h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[15px] text-white placeholder:text-rusa-text-2"
                  />
                  {policyError ? (
                    <p role="alert" className="text-[12px] text-rusa-accent">
                      {policyError}
                    </p>
                  ) : (
                    <p className="text-[12px] text-rusa-text-2">
                      Pilih contoh cepat di bawah atau ketik aksi sendiri.
                    </p>
                  )}
                </div>
                <div className="flex flex-wrap gap-2">
                  {[
                    'cek health komponen',
                    'baca .env',
                    'push ke main',
                    'publikasi tanpa persetujuan',
                  ].map((preset) => (
                    <button
                      key={preset}
                      type="button"
                      onClick={() => {
                        setPolicyAction(preset);
                        setPolicyError(null);
                        void runPolicyEvaluation(preset);
                      }}
                      className="min-h-[48px] md:min-h-[44px] rounded-[12px] border border-rusa-line bg-rusa-bg px-3 text-[12px] text-rusa-text-2 hover:bg-rusa-surface-2 hover:text-white rusa-press rusa-transition"
                    >
                      {preset}
                    </button>
                  ))}
                </div>
                <button
                  type="submit"
                  className="h-12 md:h-11 rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
                >
                  Evaluasi policy
                </button>
              </form>
            </div>

            <div className="border-t border-rusa-line pt-4 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[20px] font-semibold text-white">
                  {policyResult.decision}
                </span>
                <StatusChip
                  label={policyResult.decision === 'ALLOW' ? 'DIIZINKAN' : 'DITOLAK'}
                  tone={policyResult.decision === 'ALLOW' ? 'accent' : 'default'}
                />
              </div>
              <p className="text-[13.5px] leading-[1.55] text-rusa-text-2">
                {policyResult.reason}
              </p>
              <details className="group">
                <summary className="inline-flex min-h-[44px] cursor-pointer list-none items-center gap-1 text-[12px] font-medium text-rusa-accent">
                  <ChevronDown
                    className="h-4 w-4 transition-transform group-open:rotate-180"
                    strokeWidth={1.75}
                  />
                  <span>Lihat detail kode</span>
                </summary>
                <div className="mt-2 space-y-1 text-[12px] text-rusa-text-2 tabular-nums">
                  <div>Sumber evaluasi: {policySource === 'backend' ? 'Backend /api/policy/evaluate' : 'Mode lokal (fallback)'}</div>
                  <div>Kode alasan: {policyResult.reasonCode}</div>
                  <div>Gerbang: {policyResult.gate}</div>
                </div>
              </details>
            </div>
          </section>
        </div>

        <footer className="border-t border-rusa-line pt-4 text-[13.5px] leading-[1.6] text-rusa-text-2">
          <span className="font-semibold text-white">Catatan versi & batasan:</span>{' '}
          {HONEST_LABELS.dashboardLimit}
        </footer>
      </div>
    </div>
  );
};
