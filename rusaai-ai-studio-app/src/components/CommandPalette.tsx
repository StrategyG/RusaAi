import React, {useEffect, useMemo, useRef, useState} from 'react';
import {
  Activity,
  BookOpen,
  Bot,
  CalendarClock,
  FolderKanban,
  LayoutGrid,
  MessageSquare,
  PanelRight,
  Plug,
  Plus,
  Search,
  Sparkles,
  Workflow,
  X,
} from 'lucide-react';
import type {ChatSession, NavView} from '../types/rusa';
import {formatJakartaShortTime} from '../lib/engine';

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  sessions: ChatSession[];
  onNavigate: (view: NavView) => void;
  onSelectSession: (id: string) => void;
  onNewSession: () => void;
  onTogglePanel: () => void;
}

interface PaletteAction {
  id: string;
  group: 'Aksi cepat' | 'Layar' | 'Riwayat chat';
  label: string;
  meta: string;
  icon: React.ComponentType<{className?: string; strokeWidth?: number}>;
  run: () => void;
}

export const CommandPalette: React.FC<CommandPaletteProps> = ({
  open,
  onClose,
  sessions,
  onNavigate,
  onSelectSession,
  onNewSession,
  onTogglePanel,
}) => {
  const [query, setQuery] = useState('');
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (open) {
      setQuery('');
      requestAnimationFrame(() => inputRef.current?.focus());
    }
  }, [open]);

  const actions: PaletteAction[] = useMemo(() => {
    const quick: PaletteAction[] = [
      {
        id: 'act-new',
        group: 'Aksi cepat',
        label: 'Orchestrator Baru',
        meta: 'Ctrl/Cmd+Shift+O',
        icon: Plus,
        run: () => onNewSession(),
      },
      {
        id: 'act-panel',
        group: 'Aksi cepat',
        label: 'Buka / Tutup Panel kerja',
        meta: 'Esc untuk tutup',
        icon: PanelRight,
        run: () => onTogglePanel(),
      },
    ];

    const views: PaletteAction[] = [
      {id: 'nav-chat', group: 'Layar', label: 'Chat', meta: 'Orchestrator lokal', icon: MessageSquare, run: () => onNavigate('chat')},
      {id: 'nav-dashboard', group: 'Layar', label: 'Dashboard', meta: 'Status, routing & policy', icon: Activity, run: () => onNavigate('dashboard')},
      {id: 'nav-worker', group: 'Layar', label: 'Worker', meta: 'Sub-chat, WIP & QC', icon: Bot, run: () => onNavigate('worker')},
      {id: 'nav-mcp', group: 'Layar', label: 'Plugin MCP', meta: 'NOT VERIFIED', icon: Plug, run: () => onNavigate('mcp')},
      {id: 'nav-skill', group: 'Layar', label: 'Skill', meta: 'Preferensi lokal', icon: Sparkles, run: () => onNavigate('skill')},
      {id: 'nav-flow', group: 'Layar', label: 'Mode Flow', meta: 'Lokal vs VPS', icon: Workflow, run: () => onNavigate('mode-flow')},
      {id: 'nav-template', group: 'Layar', label: 'Template', meta: 'Pustaka siap isi', icon: BookOpen, run: () => onNavigate('template')},
      {id: 'nav-proyek', group: 'Layar', label: 'Proyek', meta: 'Sumber terisolasi', icon: FolderKanban, run: () => onNavigate('proyek')},
      {id: 'nav-jadwal', group: 'Layar', label: 'Terjadwal', meta: 'Asia/Jakarta (WIB)', icon: CalendarClock, run: () => onNavigate('terjadwal')},
      {id: 'nav-menu', group: 'Layar', label: 'Menu & Pengaturan', meta: 'Kenyamanan & shortcut', icon: LayoutGrid, run: () => onNavigate('menu')},
    ];

    const chatItems: PaletteAction[] = sessions.map((s) => ({
      id: `chat-${s.id}`,
      group: 'Riwayat chat',
      label: s.title,
      meta: `${s.messages.length} pesan · ${formatJakartaShortTime(s.updatedAt)}`,
      icon: MessageSquare,
      run: () => {
        onSelectSession(s.id);
        onNavigate('chat');
      },
    }));

    return [...quick, ...views, ...chatItems];
  }, [sessions, onNavigate, onSelectSession, onNewSession, onTogglePanel]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return actions;
    return actions.filter(
      (a) =>
        a.label.toLowerCase().includes(q) ||
        a.meta.toLowerCase().includes(q) ||
        a.group.toLowerCase().includes(q),
    );
  }, [actions, query]);

  if (!open) return null;

  const groups: PaletteAction['group'][] = ['Aksi cepat', 'Layar', 'Riwayat chat'];

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Pencarian cepat dan perintah RusaAi"
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/80 px-4 pt-[12vh]"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="rusa-composer-shadow w-full max-w-[560px] overflow-hidden rounded-[22px] border border-rusa-line bg-rusa-surface-3">
        <div className="flex items-center gap-2 border-b border-rusa-line px-4 py-2">
          <Search className="h-5 w-5 shrink-0 text-rusa-text-2" strokeWidth={1.75} />
          <input
            ref={inputRef}
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Cari layar, riwayat chat, atau perintah..."
            aria-label="Cari layar, riwayat chat, atau perintah"
            className="h-12 flex-1 bg-transparent text-[15px] text-white placeholder:text-rusa-text-2 focus-visible:outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            aria-label="Tutup pencarian cepat"
            title="Tutup (Esc)"
            className="flex h-12 w-12 md:h-11 md:w-11 shrink-0 items-center justify-center rounded-[12px] text-rusa-text-2 hover:bg-rusa-surface hover:text-white rusa-press"
          >
            <X className="h-5 w-5" strokeWidth={1.75} />
          </button>
        </div>

        <div className="max-h-[60vh] overflow-y-auto p-3 space-y-4">
          {filtered.length === 0 ? (
            <p className="px-3 py-6 text-center text-[13.5px] text-rusa-text-2">
              Tidak ditemukan hasil untuk &ldquo;{query}&rdquo;.
            </p>
          ) : (
            groups.map((grp) => {
              const items = filtered.filter((a) => a.group === grp);
              if (items.length === 0) return null;
              return (
                <div key={grp} className="space-y-1">
                  <div className="px-3 pb-1 text-[12px] font-medium uppercase tracking-[0.08em] text-rusa-text-2">
                    {grp}
                  </div>
                  {items.map((item) => {
                    const Icon = item.icon;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => {
                          item.run();
                          onClose();
                        }}
                        className="flex min-h-[48px] md:min-h-[44px] w-full items-center gap-3 rounded-[12px] px-3 py-2 text-left hover:bg-rusa-surface rusa-press rusa-transition"
                      >
                        <Icon
                          className="h-5 w-5 shrink-0 text-rusa-accent"
                          strokeWidth={1.75}
                        />
                        <span className="min-w-0 flex-1 truncate text-[13.5px] font-medium text-white">
                          {item.label}
                        </span>
                        <span className="shrink-0 text-[12px] text-rusa-text-2">
                          {item.meta}
                        </span>
                      </button>
                    );
                  })}
                </div>
              );
            })
          )}
        </div>

        <div className="border-t border-rusa-line px-4 py-2 text-[12px] text-rusa-text-2">
          Tekan Esc untuk menutup · Ctrl/Cmd+K untuk membuka kapan saja
        </div>
      </div>
    </div>
  );
};
