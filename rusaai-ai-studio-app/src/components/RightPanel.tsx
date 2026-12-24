import React from 'react';
import {ArrowRight, X} from 'lucide-react';
import type {
  FlowMode,
  McpPlugin,
  NavView,
  ProjectItem,
  RightPanelTab,
  WorkerTask,
} from '../types/rusa';
import {HONEST_LABELS, formatJakartaTime} from '../lib/engine';
import {
  getBackendChipLabel,
  type BackendDisplayMode,
} from '../lib/api';
import {StatusChip} from './StatusChip';
import {SyncBadge} from './SyncBadge';

interface RightPanelProps {
  open: boolean;
  onClose: () => void;
  activeTab: RightPanelTab;
  onChangeTab: (tab: RightPanelTab) => void;
  tasks: WorkerTask[];
  activeProject: ProjectItem | null;
  plugins: McpPlugin[];
  flowMode: FlowMode;
  backendDisplayMode: BackendDisplayMode;
  backendStorageLabel: string;
  onRetryTaskSync: (taskId: string) => void;
  onNavigate: (view: NavView) => void;
}

const TABS: {id: RightPanelTab; label: string}[] = [
  {id: 'tugas', label: 'Tugas'},
  {id: 'sumber', label: 'Sumber'},
  {id: 'status', label: 'Status'},
];

export const RightPanel: React.FC<RightPanelProps> = ({
  open,
  onClose,
  activeTab,
  onChangeTab,
  tasks,
  activeProject,
  plugins,
  flowMode,
  backendDisplayMode,
  backendStorageLabel,
  onRetryTaskSync,
  onNavigate,
}) => {
  if (!open) return null;

  const content = (
    <div className="flex h-full w-full flex-col border-l border-rusa-line bg-rusa-surface-3 text-white">
      {/* Slim 56px panel header aligned with main header */}
      <div className="flex h-14 shrink-0 items-center justify-between gap-2 border-b border-rusa-line px-4">
        <span className="text-[15px] font-semibold leading-[1.3]">Panel kerja</span>
        <button
          type="button"
          onClick={onClose}
          aria-label="Tutup panel kanan"
          title="Tutup Panel kerja (Esc)"
          className="flex h-12 w-12 md:h-11 md:w-11 items-center justify-center rounded-[12px] text-rusa-text-2 hover:bg-rusa-surface hover:text-white rusa-press rusa-transition"
        >
          <X className="h-5 w-5" strokeWidth={1.75} />
        </button>
      </div>

      {/* Tabs */}
      <div
        role="tablist"
        aria-label="Bagian panel kanan"
        className="flex items-center gap-1 border-b border-rusa-line px-3 py-2"
      >
        {TABS.map((tab) => {
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => onChangeTab(tab.id)}
              className={`min-h-[48px] md:min-h-[44px] flex-1 rounded-[12px] px-2 text-[13.5px] whitespace-nowrap rusa-press rusa-transition ${
                active
                  ? 'bg-rusa-surface-2 font-medium text-white'
                  : 'text-rusa-text-2 hover:bg-rusa-surface hover:text-white'
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Hairline-divided body content (no stacked card-in-card) */}
      <div className="flex-1 overflow-y-auto px-4 py-4">
        {activeTab === 'tugas' && (
          <div className="space-y-4">
            <div className="flex items-center justify-between text-[12px] text-rusa-text-2">
              <span className="tabular-nums">{tasks.length} tugas tercatat</span>
              <button
                type="button"
                onClick={() => onNavigate('worker')}
                className="inline-flex min-h-[44px] items-center gap-1 text-[13.5px] text-rusa-accent hover:opacity-85 rusa-transition"
              >
                <span>Kelola</span>
                <ArrowRight className="h-4 w-4" strokeWidth={1.75} />
              </button>
            </div>
            {tasks.length === 0 ? (
              <div className="flex flex-col items-start gap-3 border-t border-rusa-line pt-4">
                <p className="text-[13.5px] leading-[1.6] text-rusa-text-2">
                  Belum ada tugas worker. Gunakan perintah &ldquo;tugaskan Produksi: cek health komponen&rdquo; di chat.
                </p>
                <button
                  type="button"
                  onClick={() => onNavigate('worker')}
                  className="h-12 md:h-11 rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
                >
                  Buka Worker
                </button>
              </div>
            ) : (
              <div className="divide-y divide-rusa-line border-t border-b border-rusa-line">
                {[...tasks].sort((a, b) => b.createdAt.localeCompare(a.createdAt)).map((task) => (
                  <article key={task.id} className="py-3 space-y-2">
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="text-[13.5px] font-semibold leading-[1.4] text-white">
                        {task.title}
                      </h3>
                      <StatusChip
                        label={`${task.tier} ${task.decision}`}
                        tone={task.decision === 'ALLOW' ? 'accent' : 'default'}
                      />
                    </div>
                    <div className="text-[12px] text-rusa-text-2 break-words">
                      {task.workerName} · {task.status}
                      {task.isProductionHandoff ? ` · QC ${task.qcStatus}` : ''}
                    </div>
                    <SyncBadge
                      state={task.syncState}
                      errorText={task.syncError}
                      onRetry={() => onRetryTaskSync(task.id)}
                    />
                    <p className="text-[12px] leading-[1.5] text-rusa-text-2 break-words">
                      {task.reason}
                    </p>
                    <details>
                      <summary className="flex min-h-[44px] cursor-pointer items-center text-[12px] text-rusa-accent">
                        Riwayat transisi ({task.transitions.length})
                      </summary>
                      <ul className="space-y-2 pb-2 text-[12px] text-rusa-text-2">
                        {task.transitions.map((tr, idx) => (
                          <li key={`${task.id}-tr-${idx}`} className="leading-[1.5]">
                            <span className="font-medium text-white tabular-nums">
                              {tr.from} → {tr.to}
                            </span>
                            {' · '}
                            <span>{formatJakartaTime(tr.at)}</span>
                            <div>{tr.reason}</div>
                          </li>
                        ))}
                      </ul>
                    </details>
                  </article>
                ))}
              </div>
            )}
          </div>
        )}

        {activeTab === 'sumber' && (
          <div className="space-y-4">
            <p className="text-[12px] leading-[1.55] text-rusa-text-2">
              Isolasi antarproyek aktif: hanya menampilkan sumber milik proyek yang sedang dibuka.
            </p>
            {!activeProject ? (
              <div className="space-y-3 border-t border-rusa-line pt-4">
                <p className="text-[13.5px] text-rusa-text-2">
                  Belum ada proyek aktif dipilih.
                </p>
                <button
                  type="button"
                  onClick={() => onNavigate('proyek')}
                  className="h-11 rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
                >
                  Buka Proyek
                </button>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="border-t border-rusa-line pt-4 space-y-1">
                  <div className="text-[15px] font-semibold text-white">
                    {activeProject.name}
                  </div>
                  <p className="text-[13.5px] leading-[1.55] text-rusa-text-2">
                    {activeProject.instructions}
                  </p>
                </div>
                {activeProject.sources.length === 0 ? (
                  <p className="border-t border-rusa-line pt-3 text-[13.5px] text-rusa-text-2">
                    Proyek ini belum memiliki sumber teks lokal.
                  </p>
                ) : (
                  <div className="divide-y divide-rusa-line border-t border-b border-rusa-line">
                    {activeProject.sources.map((src) => (
                      <div key={src.id} className="py-3 space-y-1">
                        <div className="truncate text-[13.5px] font-semibold text-white">
                          {src.title}
                        </div>
                        <p className="line-clamp-3 text-[12px] leading-[1.5] text-rusa-text-2">
                          {src.content}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
                <button
                  type="button"
                  onClick={() => onNavigate('proyek')}
                  className="h-11 w-full rounded-[12px] border border-rusa-line bg-rusa-surface text-[13.5px] font-medium text-white hover:bg-rusa-surface-2 rusa-press rusa-transition"
                >
                  Kelola sumber proyek
                </button>
              </div>
            )}
          </div>
        )}

        {activeTab === 'status' && (
          <div className="divide-y divide-rusa-line border-t border-b border-rusa-line">
            <div className="py-3 space-y-2">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <span className="text-[13.5px] font-semibold text-white">
                  Backend RusaAi
                </span>
                <StatusChip
                  label={getBackendChipLabel(backendDisplayMode)}
                  tone={backendDisplayMode === 'permanent' ? 'accent' : 'default'}
                  dot={backendDisplayMode === 'permanent'}
                />
              </div>
              <p className="text-[12px] leading-[1.55] text-rusa-text-2 break-words">
                {backendDisplayMode === 'permanent'
                  ? 'Terverifikasi melalui probe tulis-baca Cloud Firestore (asia-southeast2 Jakarta, paket Spark).'
                  : backendDisplayMode === 'syncing'
                    ? 'Sedang memverifikasi koneksi dan menyinkronkan data...'
                    : backendDisplayMode === 'preview'
                      ? `${backendStorageLabel} — Mode lokal aktif. Data hanya di perangkat ini (sementara).`
                      : 'Offline — tersimpan lokal (fallback). Mode lokal aktif. Data hanya di perangkat ini (sementara).'}
              </p>
            </div>
            <div className="py-3 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[13.5px] font-semibold text-white">
                  RusaAi lokal
                </span>
                <StatusChip label="SIAP · Rp0" tone="accent" dot />
              </div>
              <p className="text-[12px] leading-[1.5] text-rusa-text-2">
                Berjalan lokal di browser dengan localStorage.
              </p>
            </div>
            {plugins.map((plugin) => (
              <div key={plugin.id} className="py-3 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-[13.5px] font-semibold text-white">
                    {plugin.name}
                  </span>
                  <StatusChip label="NOT VERIFIED" />
                </div>
                <p className="text-[12px] leading-[1.5] text-rusa-text-2">
                  {plugin.enabled ? 'Aktif lokal' : 'Nonaktif lokal'} · layanan terpisah di VPS.
                </p>
              </div>
            ))}
            <div className="py-3 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[13.5px] font-semibold text-white">
                  Mode Flow
                </span>
                <StatusChip label="NOT VERIFIED" />
              </div>
              <p className="text-[12px] leading-[1.5] text-rusa-text-2">
                Pilihan lokal: {flowMode === 'mode-flow' ? 'Mode Flow' : 'Lokal'}. {HONEST_LABELS.modeFlow}.
              </p>
            </div>
            <div className="py-3 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[13.5px] font-semibold text-white">
                  Model besar
                </span>
                <StatusChip label="BLOCKED" />
              </div>
              <p className="text-[12px] leading-[1.5] text-rusa-text-2">
                {HONEST_LABELS.bigModel}. Tidak ada API key atau backend eksternal.
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop right panel: strictly 320px */}
      <aside className="hidden lg:flex h-full w-[320px] shrink-0 flex-col">
        {content}
      </aside>
      {/* Tablet/mobile overlay drawer */}
      <div className="fixed inset-0 z-40 flex lg:hidden">
        <button
          type="button"
          aria-label="Tutup latar panel kanan"
          onClick={onClose}
          className="flex-1 bg-black/80"
        />
        <aside className="fixed inset-y-0 right-0 z-50 w-[320px] max-w-[90vw]">
          {content}
        </aside>
      </div>
    </>
  );
};
