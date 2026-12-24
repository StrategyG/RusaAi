import React, {useState} from 'react';
import {
  Activity,
  BookOpen,
  Bot,
  CalendarClock,
  FolderKanban,
  Keyboard,
  Plug,
  Sparkles,
  Trash2,
  Workflow,
} from 'lucide-react';
import type {
  DensitySetting,
  MotionSetting,
  NavView,
  PanelDefaultSetting,
  TextSizeSetting,
} from '../types/rusa';
import {
  getBackendChipLabel,
  type AuthUiState,
  type BackendDisplayMode,
} from '../lib/api';
import {StatusChip} from './StatusChip';

interface MenuViewProps {
  onNavigate: (view: NavView) => void;
  backendDisplayMode: BackendDisplayMode;
  authUiState: AuthUiState;
  authError: string | null;
  userDisplayName: string | null;
  userEmail: string | null;
  onSignInGoogle: () => void;
  onSignOutGoogle: () => void;
  textSize: TextSizeSetting;
  onChangeTextSize: (s: TextSizeSetting) => void;
  density: DensitySetting;
  onChangeDensity: (d: DensitySetting) => void;
  panelDefaultOpen: PanelDefaultSetting;
  onChangePanelDefaultOpen: (p: PanelDefaultSetting) => void;
  motion: MotionSetting;
  onChangeMotion: (m: MotionSetting) => void;
  onClearChatHistory: () => void;
  sessionCount: number;
}

const MENU_GRID: {
  id: NavView;
  title: string;
  desc: string;
  icon: React.ComponentType<{className?: string; strokeWidth?: number}>;
}[] = [
  {id: 'template', title: 'Pustaka', desc: 'Template tugas, worker, jadwal, proyek, dan prompt.', icon: BookOpen},
  {id: 'proyek', title: 'Proyek', desc: 'Sumber teks lokal terisolasi & Agent AI proyek.', icon: FolderKanban},
  {id: 'worker', title: 'Worker', desc: 'Worker sub-chat, batas WIP 3, dan QC.', icon: Bot},
  {id: 'terjadwal', title: 'Terjadwal', desc: 'Jadwal perintah lokal Asia/Jakarta (WIB).', icon: CalendarClock},
  {id: 'mcp', title: 'Plugin MCP', desc: 'Klien Verity & Zero-Cost Studio (NOT VERIFIED).', icon: Plug},
  {id: 'skill', title: 'Skill / Sesuaikan', desc: 'Saklar preferensi lokal RusaAi.', icon: Sparkles},
  {id: 'dashboard', title: 'Dashboard', desc: 'Status komponen, routing, dan evaluasi policy.', icon: Activity},
  {id: 'mode-flow', title: 'Mode Flow', desc: 'Preferensi Lokal Rp0 vs Mode Flow VPS.', icon: Workflow},
];

const SHORTCUTS = [
  {keys: 'Ctrl / Cmd + K', desc: 'Buka pencarian cepat layar, riwayat, dan perintah'},
  {keys: 'Ctrl / Cmd + Shift + O', desc: 'Buat sesi Orchestrator Baru'},
  {keys: 'Esc', desc: 'Tutup dialog, laci navigasi, atau Panel kerja'},
  {keys: 'Enter (desktop)', desc: 'Kirim pesan di composer Chat'},
  {keys: 'Shift + Enter', desc: 'Buat baris baru di composer Chat'},
];

export const MenuView: React.FC<MenuViewProps> = ({
  onNavigate,
  backendDisplayMode,
  authUiState,
  authError,
  userDisplayName,
  userEmail,
  onSignInGoogle,
  onSignOutGoogle,
  textSize,
  onChangeTextSize,
  density,
  onChangeDensity,
  panelDefaultOpen,
  onChangePanelDefaultOpen,
  motion,
  onChangeMotion,
  onClearChatHistory,
  sessionCount,
}) => {
  const [confirmClear, setConfirmClear] = useState(false);

  return (
    <div className="h-full overflow-y-auto bg-rusa-bg px-4 md:px-6 py-6">
      <div className="mx-auto max-w-[960px] space-y-6">
        <header className="space-y-2">
          <h1 className="text-[20px] font-semibold leading-[1.3] text-white">
            Menu & Pustaka
          </h1>
          <p className="max-w-[68ch] text-[15px] leading-[1.55] text-rusa-text-2">
            Akses seluruh layar dan pengaturan kenyamanan lokal yang langsung berlaku tanpa muat ulang.
          </p>
        </header>

        <section
          aria-label="Menu ruang kerja"
          className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 items-stretch"
        >
          {MENU_GRID.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onNavigate(item.id)}
                className="flex h-full min-h-[104px] flex-col items-start justify-between gap-3 rounded-[16px] border border-rusa-line bg-rusa-surface p-4 text-left hover:bg-rusa-surface-2 rusa-press rusa-transition"
              >
                <Icon className="h-5 w-5 text-rusa-accent" strokeWidth={1.75} />
                <div className="space-y-1">
                  <div className="text-[15px] font-semibold leading-[1.3] text-white">
                    {item.title}
                  </div>
                  <p className="line-clamp-2 text-[13.5px] leading-[1.5] text-rusa-text-2">
                    {item.desc}
                  </p>
                </div>
              </button>
            );
          })}
        </section>

        {/* Cloud Firestore & Optional Google Sign-In */}
        <section aria-label="Akun Firestore" className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-[15px] font-semibold text-white">
              Penyimpanan Cloud Firestore (opsional)
            </h2>
            <StatusChip
              label={getBackendChipLabel(backendDisplayMode)}
              tone={backendDisplayMode === 'permanent' ? 'accent' : 'default'}
              dot={backendDisplayMode === 'permanent'}
            />
          </div>
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-[16px] border border-rusa-line bg-rusa-surface p-4">
            <div className="min-w-0 flex-1 space-y-1 text-[13.5px] leading-[1.55] text-rusa-text-2 break-words">
              {authUiState === 'signing-in' ? (
                <p>Sedang masuk dengan Google…</p>
              ) : authUiState === 'error' ? (
                <p className="text-rusa-accent">
                  {authError || 'Gagal masuk Google. Anda tetap bisa memakai mode lokal.'}
                </p>
              ) : authUiState === 'signed-in' && userEmail ? (
                backendDisplayMode === 'permanent' ? (
                  <p>
                    Masuk sebagai{' '}
                    <span className="font-medium text-white">
                      {userDisplayName ? `${userDisplayName} (${userEmail})` : userEmail}
                    </span>
                    . Probe tulis-baca Cloud Firestore lulus (asia-southeast2 Jakarta, paket Spark).
                  </p>
                ) : backendDisplayMode === 'syncing' ? (
                  <p>
                    Masuk sebagai{' '}
                    <span className="font-medium text-white">
                      {userDisplayName ? `${userDisplayName} (${userEmail})` : userEmail}
                    </span>
                    . Sedang memeriksa probe dan menyinkronkan ke Cloud Firestore…
                  </p>
                ) : backendDisplayMode === 'offline' ? (
                  <p>
                    Masuk sebagai{' '}
                    <span className="font-medium text-white">
                      {userDisplayName ? `${userDisplayName} (${userEmail})` : userEmail}
                    </span>
                    . Offline — tersimpan lokal (fallback). Data akan disinkronkan saat online kembali.
                  </p>
                ) : (
                  <p>
                    Masuk sebagai{' '}
                    <span className="font-medium text-white">
                      {userDisplayName ? `${userDisplayName} (${userEmail})` : userEmail}
                    </span>
                    . Cloud Firestore belum terverifikasi permanen — memakai penyimpanan sementara/lokal sebagai fallback.
                  </p>
                )
              ) : (
                <p>
                  Mode lokal aktif. Data hanya di perangkat ini (sementara). Masuk Google opsional untuk mengaktifkan Cloud Firestore tanpa menghapus data lokal.
                </p>
              )}
            </div>
            {authUiState === 'signed-in' && userEmail ? (
              <button
                type="button"
                onClick={onSignOutGoogle}
                className="min-h-[48px] shrink-0 rounded-[12px] border border-rusa-line bg-rusa-bg px-4 text-[13.5px] font-medium text-white hover:bg-rusa-surface-2 rusa-press rusa-transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rusa-accent"
              >
                Keluar
              </button>
            ) : (
              <button
                type="button"
                onClick={onSignInGoogle}
                disabled={authUiState === 'signing-in'}
                className="min-h-[48px] shrink-0 rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 disabled:opacity-60 rusa-press rusa-transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rusa-accent"
              >
                {authUiState === 'signing-in'
                  ? 'Sedang masuk…'
                  : authUiState === 'error'
                    ? 'Coba Lagi'
                    : 'Masuk Google'}
              </button>
            )}
          </div>
        </section>

        {/* Comfort Settings */}
        <section aria-label="Pengaturan kenyamanan" className="space-y-4">
          <h2 className="text-[15px] font-semibold text-white">
            Pengaturan kenyamanan
          </h2>

          <div className="divide-y divide-rusa-line border-t border-b border-rusa-line">
            {/* Ukuran teks */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 py-3">
              <div>
                <div className="text-[15px] font-semibold text-white">
                  Ukuran teks
                </div>
                <div className="text-[13.5px] text-rusa-text-2">
                  Mengatur skala teks seluruh aplikasi (default Sedang).
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {(
                  [
                    {id: 'small', label: 'Kecil'},
                    {id: 'medium', label: 'Sedang'},
                    {id: 'large', label: 'Besar'},
                  ] as const
                ).map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => onChangeTextSize(opt.id)}
                    aria-pressed={textSize === opt.id}
                    className={`min-h-[48px] md:min-h-[44px] rounded-[12px] border px-4 text-[13.5px] font-medium rusa-press rusa-transition ${
                      textSize === opt.id
                        ? 'border-rusa-accent bg-rusa-surface-2 text-white'
                        : 'border-rusa-line bg-rusa-bg text-rusa-text-2 hover:bg-rusa-surface hover:text-white'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Kepadatan */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 py-3">
              <div>
                <div className="text-[15px] font-semibold text-white">
                  Kepadatan
                </div>
                <div className="text-[13.5px] text-rusa-text-2">
                  Atur ritme jarak daftar dan kartu (default Nyaman).
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {(
                  [
                    {id: 'comfortable', label: 'Nyaman'},
                    {id: 'compact', label: 'Ringkas'},
                  ] as const
                ).map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => onChangeDensity(opt.id)}
                    aria-pressed={density === opt.id}
                    className={`min-h-[48px] md:min-h-[44px] rounded-[12px] border px-4 text-[13.5px] font-medium rusa-press rusa-transition ${
                      density === opt.id
                        ? 'border-rusa-accent bg-rusa-surface-2 text-white'
                        : 'border-rusa-line bg-rusa-bg text-rusa-text-2 hover:bg-rusa-surface hover:text-white'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Panel kerja default */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 py-3">
              <div>
                <div className="text-[15px] font-semibold text-white">
                  Panel kerja default
                </div>
                <div className="text-[13.5px] text-rusa-text-2">
                  Status awal panel kanan saat aplikasi dibuka (default Tertutup).
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {(
                  [
                    {id: 'closed', label: 'Tertutup'},
                    {id: 'open', label: 'Terbuka'},
                  ] as const
                ).map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => onChangePanelDefaultOpen(opt.id)}
                    aria-pressed={panelDefaultOpen === opt.id}
                    className={`min-h-[48px] md:min-h-[44px] rounded-[12px] border px-4 text-[13.5px] font-medium rusa-press rusa-transition ${
                      panelDefaultOpen === opt.id
                        ? 'border-rusa-accent bg-rusa-surface-2 text-white'
                        : 'border-rusa-line bg-rusa-bg text-rusa-text-2 hover:bg-rusa-surface hover:text-white'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Gerak */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 py-3">
              <div>
                <div className="text-[15px] font-semibold text-white">Gerak</div>
                <div className="text-[13.5px] text-rusa-text-2">
                  Menghormati prefers-reduced-motion sistem.
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {(
                  [
                    {id: 'smooth', label: 'Halus'},
                    {id: 'reduce', label: 'Kurangi'},
                  ] as const
                ).map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => onChangeMotion(opt.id)}
                    aria-pressed={motion === opt.id}
                    className={`min-h-[48px] md:min-h-[44px] rounded-[12px] border px-4 text-[13.5px] font-medium rusa-press rusa-transition ${
                      motion === opt.id
                        ? 'border-rusa-accent bg-rusa-surface-2 text-white'
                        : 'border-rusa-line bg-rusa-bg text-rusa-text-2 hover:bg-rusa-surface hover:text-white'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Hapus riwayat chat lokal */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 py-3">
              <div>
                <div className="text-[15px] font-semibold text-white">
                  Hapus riwayat chat lokal
                </div>
                <div className="text-[13.5px] text-rusa-text-2 tabular-nums">
                  Menghapus {sessionCount} sesi dari browser ini (bisa diurungkan 5 detik).
                </div>
              </div>
              {!confirmClear ? (
                <button
                  type="button"
                  onClick={() => setConfirmClear(true)}
                  className="inline-flex min-h-[48px] md:min-h-[44px] items-center justify-center gap-2 rounded-[12px] border border-rusa-line bg-rusa-bg px-4 text-[13.5px] font-medium text-white hover:bg-rusa-surface-2 rusa-press rusa-transition"
                >
                  <Trash2 className="h-4 w-4" strokeWidth={1.75} />
                  Hapus riwayat
                </button>
              ) : (
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      onClearChatHistory();
                      setConfirmClear(false);
                    }}
                    className="min-h-[48px] md:min-h-[44px] rounded-[12px] bg-white px-4 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
                  >
                    Ya, hapus
                  </button>
                  <button
                    type="button"
                    onClick={() => setConfirmClear(false)}
                    className="min-h-[48px] md:min-h-[44px] rounded-[12px] border border-rusa-line bg-rusa-bg px-4 text-[13.5px] text-rusa-text-2 hover:bg-rusa-surface hover:text-white rusa-press rusa-transition"
                  >
                    Batal
                  </button>
                </div>
              )}
            </div>
          </div>
        </section>

        {/* Keyboard shortcuts reference */}
        <section aria-label="Daftar shortcut keyboard" className="space-y-3">
          <div className="flex items-center gap-2">
            <Keyboard className="h-5 w-5 text-rusa-accent" strokeWidth={1.75} />
            <h2 className="text-[15px] font-semibold text-white">
              Shortcut keyboard
            </h2>
          </div>
          <div className="divide-y divide-rusa-line border-t border-b border-rusa-line">
            {SHORTCUTS.map((sc) => (
              <div
                key={sc.keys}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 py-3 text-[13.5px]"
              >
                <span className="text-rusa-text-2">{sc.desc}</span>
                <kbd className="self-start sm:self-auto rounded-[12px] border border-rusa-line bg-rusa-surface px-3 py-1 text-[12px] font-medium text-white whitespace-nowrap">
                  {sc.keys}
                </kbd>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
};
