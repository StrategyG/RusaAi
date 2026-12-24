import React, {useMemo, useState} from 'react';
import {
  Activity,
  BookOpen,
  Bot,
  CalendarClock,
  ChevronRight,
  FolderKanban,
  LayoutGrid,
  MessageSquare,
  Plug,
  Plus,
  Search,
  Sparkles,
  Trash2,
  Workflow,
  X,
} from 'lucide-react';
import type {
  ChatSession,
  FlowMode,
  McpPlugin,
  NavView,
  Worker,
} from '../types/rusa';
import {formatJakartaShortTime, MAX_ACTIVE_WORKERS} from '../lib/engine';
import {
  getBackendChipLabel,
  type BackendDisplayMode,
} from '../lib/api';
import {StatusChip} from './StatusChip';

interface SidebarProps {
  activeView: NavView;
  onNavigate: (view: NavView) => void;
  sessions: ChatSession[];
  activeSessionId: string;
  onSelectSession: (id: string) => void;
  onNewSession: () => void;
  onDeleteSession: (id: string) => void;
  onOpenCommandPalette: () => void;
  workers: Worker[];
  onSelectWorkerView: () => void;
  plugins: McpPlugin[];
  flowMode: FlowMode;
  backendDisplayMode: BackendDisplayMode;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const NAV_ITEMS: {
  id: NavView;
  label: string;
  icon: React.ComponentType<{className?: string; strokeWidth?: number}>;
}[] = [
  {id: 'chat', label: 'Chat', icon: MessageSquare},
  {id: 'dashboard', label: 'Dashboard', icon: Activity},
  {id: 'mcp', label: 'Plugin MCP', icon: Plug},
  {id: 'skill', label: 'Skill', icon: Sparkles},
  {id: 'mode-flow', label: 'Mode Flow', icon: Workflow},
  {id: 'template', label: 'Template', icon: BookOpen},
  {id: 'proyek', label: 'Proyek', icon: FolderKanban},
  {id: 'terjadwal', label: 'Terjadwal', icon: CalendarClock},
  {id: 'worker', label: 'Worker', icon: Bot},
  {id: 'menu', label: 'Menu', icon: LayoutGrid},
];

function getSessionSnippet(session: ChatSession): string {
  const last = [...session.messages]
    .reverse()
    .find((m) => m.role === 'user' && m.content.trim().length > 0);
  if (!last) return 'Chat kosong';
  const clean = last.content.replace(/\s+/g, ' ').trim();
  return clean.length > 48 ? `${clean.slice(0, 48)}…` : clean;
}

export const Sidebar: React.FC<SidebarProps> = ({
  activeView,
  onNavigate,
  sessions,
  activeSessionId,
  onSelectSession,
  onNewSession,
  onDeleteSession,
  onOpenCommandPalette,
  workers,
  onSelectWorkerView,
  plugins,
  flowMode,
  backendDisplayMode,
  mobileOpen,
  onCloseMobile,
}) => {
  const [searchQuery, setSearchQuery] = useState('');
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const filteredSessions = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return sessions;
    return sessions.filter((s) => {
      if (s.title.toLowerCase().includes(q)) return true;
      return s.messages.some((m) => m.content.toLowerCase().includes(q));
    });
  }, [sessions, searchQuery]);

  const activeWorkerCount = useMemo(
    () => workers.filter((w) => w.status === 'berjalan').length,
    [workers],
  );

  const mcpEnabledCount = plugins.filter((p) => p.enabled).length;
  const compactStatusLine =
    flowMode === 'mode-flow'
      ? 'MCP & Mode Flow belum terhubung'
      : mcpEnabledCount > 0
        ? `${mcpEnabledCount} MCP NOT VERIFIED`
        : 'MCP belum terhubung · lokal Rp0';

  const backendChipLabel = getBackendChipLabel(backendDisplayMode);
  const backendChipActive = backendDisplayMode === 'permanent';

  const content = (
    <div className="flex h-full w-full flex-col border-r border-rusa-line bg-rusa-surface-3 text-rusa-text">
      {/* Brand header */}
      <div className="flex items-start justify-between gap-2 border-b border-rusa-line px-4 py-4">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span
              aria-hidden="true"
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-[12px] bg-white text-[15px] font-semibold leading-none text-black"
            >
              R
            </span>
            <span className="truncate text-[16px] font-semibold leading-[1.3] text-white">
              RusaAi
            </span>
          </div>
          <p className="mt-2 line-clamp-2 text-[12px] leading-[1.5] text-rusa-text-2">
            Chat orchestrator lokal · worker sub-chat · Rp0
          </p>
        </div>
        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Tutup navigasi"
          title="Tutup navigasi (Esc)"
          className="md:hidden flex h-12 w-12 shrink-0 items-center justify-center rounded-[12px] text-rusa-text-2 hover:bg-rusa-surface hover:text-white rusa-press rusa-transition"
        >
          <X className="h-5 w-5" strokeWidth={1.75} />
        </button>
      </div>

      {/* New Orchestrator + Search + Ctrl+K button */}
      <div className="space-y-2 border-b border-rusa-line px-4 py-3">
        <button
          type="button"
          onClick={() => {
            onNewSession();
            onCloseMobile();
          }}
          title="Orchestrator Baru (Ctrl/Cmd+Shift+O)"
          className="flex min-h-[48px] md:min-h-[44px] w-full items-center justify-center gap-2 rounded-[12px] bg-white px-3 text-[13.5px] font-semibold text-black hover:opacity-90 rusa-press rusa-transition"
        >
          <Plus className="h-5 w-5 shrink-0" strokeWidth={1.75} />
          <span className="truncate">Orchestrator Baru</span>
        </button>

        <div className="flex items-center gap-2">
          <div className="relative flex-1 min-w-0">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-rusa-text-2"
              strokeWidth={1.75}
            />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Cari riwayat..."
              aria-label="Cari riwayat chat"
              className="h-10 w-full rounded-[12px] border border-rusa-line bg-rusa-bg pl-9 pr-3 text-[13.5px] text-white placeholder:text-rusa-text-2"
            />
          </div>
          <button
            type="button"
            onClick={() => {
              onCloseMobile();
              onOpenCommandPalette();
            }}
            aria-label="Buka pencarian perintah cepat"
            title="Pencarian cepat (Ctrl/Cmd+K)"
            className="hidden md:flex h-10 shrink-0 items-center justify-center rounded-[12px] border border-rusa-line bg-rusa-bg px-2 text-[12px] text-rusa-text-2 hover:bg-rusa-surface hover:text-white rusa-press"
          >
            ⌘K
          </button>
        </div>
      </div>

      {/* Scrollable menu, history & worker list */}
      <div className="flex-1 overflow-y-auto px-3 py-4 space-y-6">
        <nav aria-label="Navigasi utama" className="space-y-1">
          <div className="px-3 pb-1 text-[12px] font-medium uppercase tracking-[0.08em] text-rusa-text-2">
            Ruang kerja
          </div>
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeView === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onNavigate(item.id);
                  onCloseMobile();
                }}
                aria-current={active ? 'page' : undefined}
                className={`flex min-h-[48px] md:min-h-[44px] w-full items-center gap-3 rounded-[12px] px-3 text-left text-[13.5px] whitespace-nowrap rusa-press rusa-transition ${
                  active
                    ? 'bg-rusa-surface-2 font-medium text-white'
                    : 'text-rusa-text-2 hover:bg-rusa-surface hover:text-white'
                }`}
              >
                <Icon
                  className={`h-5 w-5 shrink-0 ${active ? 'text-rusa-accent' : ''}`}
                  strokeWidth={1.75}
                />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        <section aria-label="Riwayat chat" className="space-y-1">
          <div className="flex items-center justify-between px-3 pb-1 text-[12px] uppercase tracking-[0.08em] text-rusa-text-2">
            <span className="font-medium">Riwayat</span>
            <span className="tabular-nums">{filteredSessions.length}</span>
          </div>
          {filteredSessions.length === 0 ? (
            <p className="px-3 py-2 text-[12px] text-rusa-text-2">
              Tidak ada riwayat cocok.
            </p>
          ) : (
            filteredSessions.map((session) => {
              const isSelected =
                activeView === 'chat' && session.id === activeSessionId;
              const isConfirming = confirmDeleteId === session.id;
              return (
                <div
                  key={session.id}
                  className={`rounded-[12px] ${
                    isSelected ? 'bg-rusa-surface-2' : 'hover:bg-rusa-surface'
                  }`}
                >
                  {isConfirming ? (
                    <div className="p-2 space-y-2">
                      <p className="px-1 text-[12px] text-white">
                        Hapus &ldquo;{session.title}&rdquo;?
                      </p>
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() => {
                            onDeleteSession(session.id);
                            setConfirmDeleteId(null);
                          }}
                          className="min-h-[44px] flex-1 rounded-[12px] bg-white px-2 text-[12px] font-semibold text-black hover:opacity-90"
                        >
                          Hapus
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteId(null)}
                          className="min-h-[44px] flex-1 rounded-[12px] border border-rusa-line bg-rusa-bg px-2 text-[12px] text-rusa-text-2 hover:text-white"
                        >
                          Batal
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="flex items-start gap-1">
                      <button
                        type="button"
                        onClick={() => {
                          onSelectSession(session.id);
                          onNavigate('chat');
                          onCloseMobile();
                        }}
                        className={`flex min-h-[56px] min-w-0 flex-1 flex-col justify-center px-3 py-2 text-left rusa-press rusa-transition ${
                          isSelected
                            ? 'text-white'
                            : 'text-rusa-text-2 hover:text-white'
                        }`}
                      >
                        <div className="flex w-full items-center justify-between gap-2">
                          <span className="truncate text-[13.5px] font-medium text-white">
                            {session.title}
                          </span>
                          <span className="shrink-0 text-[12px] text-rusa-text-2 tabular-nums">
                            {formatJakartaShortTime(session.updatedAt).replace(' WIB', '')}
                          </span>
                        </div>
                        <span className="mt-0.5 truncate text-[12px] text-rusa-text-2">
                          {getSessionSnippet(session)}
                        </span>
                      </button>
                      {sessions.length > 1 && (
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteId(session.id)}
                          aria-label={`Hapus riwayat ${session.title}`}
                          title={`Hapus ${session.title}`}
                          className="mt-1 flex h-12 w-12 md:h-11 md:w-11 shrink-0 items-center justify-center rounded-[12px] text-rusa-text-2 hover:bg-rusa-surface hover:text-white rusa-press rusa-transition"
                        >
                          <Trash2 className="h-4 w-4" strokeWidth={1.75} />
                        </button>
                      )}
                    </div>
                  )}
                </div>
              );
            })
          )}
        </section>

        <section aria-label="Worker" className="space-y-1">
          <div className="flex items-center justify-between px-3 pb-1 text-[12px] uppercase tracking-[0.08em] text-rusa-text-2">
            <span className="font-medium">Worker</span>
            <span className="tabular-nums">
              {activeWorkerCount}/{MAX_ACTIVE_WORKERS}
            </span>
          </div>
          {workers.map((worker) => {
            const isRunning = worker.status === 'berjalan';
            const isBlocked = worker.status === 'terblokir';
            const dotColor = isRunning
              ? 'bg-[#7db4ff]'
              : isBlocked
                ? 'bg-[#d0d0d0]'
                : 'bg-[#3a3a3a]';
            return (
              <button
                key={worker.id}
                type="button"
                onClick={() => {
                  onSelectWorkerView();
                  onCloseMobile();
                }}
                className="flex min-h-[48px] md:min-h-[44px] w-full items-center gap-3 rounded-[12px] px-3 py-2 text-left hover:bg-rusa-surface rusa-press rusa-transition"
              >
                <span
                  aria-hidden="true"
                  className={`h-2 w-2 shrink-0 rounded-[999px] ${dotColor}`}
                />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-[13.5px] text-white">
                    {worker.name}
                  </div>
                  <div className="truncate text-[12px] text-rusa-text-2">
                    {worker.status}
                  </div>
                </div>
              </button>
            );
          })}
        </section>
      </div>

      {/* Concise clickable status footer -> Dashboard (backend chip separated from MCP/Mode Flow) */}
      <div className="border-t border-rusa-line p-2">
        <button
          type="button"
          onClick={() => {
            onNavigate('dashboard');
            onCloseMobile();
          }}
          aria-label="Lihat detail status backend dan komponen di Dashboard"
          className="flex min-h-[48px] md:min-h-[44px] w-full flex-col items-start gap-2 rounded-[12px] px-3 py-2 text-left hover:bg-rusa-surface rusa-press rusa-transition"
        >
          <StatusChip
            label={backendChipLabel}
            tone={backendChipActive ? 'accent' : 'default'}
            dot={backendChipActive}
          />
          <div className="flex w-full items-center justify-between gap-2">
            <span className="line-clamp-2 text-[12px] leading-[1.45] text-rusa-text-2">
              {compactStatusLine}
            </span>
            <ChevronRight
              className="h-4 w-4 shrink-0 text-rusa-text-2"
              strokeWidth={1.75}
            />
          </div>
        </button>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden md:flex h-full w-[240px] shrink-0 flex-col">
        {content}
      </aside>

      <div
        aria-hidden={!mobileOpen}
        className={`fixed inset-0 z-50 flex md:hidden rusa-transition ${
          mobileOpen
            ? 'pointer-events-auto opacity-100'
            : 'pointer-events-none opacity-0'
        }`}
      >
        <button
          type="button"
          tabIndex={mobileOpen ? 0 : -1}
          aria-label="Tutup navigasi dengan ketuk latar"
          onClick={onCloseMobile}
          className="flex-1 bg-black/80"
        />
        <aside
          className={`fixed inset-y-0 left-0 z-50 w-[280px] max-w-[85vw] rusa-transition ${
            mobileOpen ? 'translate-x-0' : '-translate-x-full'
          }`}
        >
          {content}
        </aside>
      </div>
    </>
  );
};
