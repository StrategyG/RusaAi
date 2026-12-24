import React, {useEffect, useMemo, useRef, useState} from 'react';
import {
  Activity,
  AlertCircle,
  ArrowUp,
  AtSign,
  Bot,
  Camera,
  Check,
  ChevronDown,
  Copy,
  FileText,
  Image as ImageIcon,
  Layers,
  Plug,
  Plus,
  Sparkles,
  Workflow,
  X,
} from 'lucide-react';
import type {
  AttachmentMeta,
  ChatMessage,
  ChatSession,
  McpPlugin,
  MentionGroup,
  MentionItem,
  PendingPrefill,
  ReasoningModeId,
  SkillItem,
  Worker,
} from '../types/rusa';
import {
  analyzeLocalTextFile,
  formatBytes,
  formatJakartaShortTime,
  HONEST_LABELS,
} from '../lib/engine';
import {makeId} from '../lib/storage';
import {requestBackendReasoning} from '../lib/api';
import {StatusChip} from './StatusChip';
import {SyncBadge} from './SyncBadge';

interface ChatViewProps {
  session: ChatSession;
  draft: string;
  onChangeDraft: (text: string) => void;
  draftSavedAt: string | null;
  isProcessing: boolean;
  workers: Worker[];
  plugins: McpPlugin[];
  skills: SkillItem[];
  reasoningMode: ReasoningModeId;
  onChangeReasoningMode: (mode: ReasoningModeId) => void;
  onSendMessage: (payload: {
    text: string;
    mentions: MentionItem[];
    attachments: AttachmentMeta[];
  }) => void;
  onRetryMessageSync?: (sessionId: string, messageId: string) => void;
  prefill: PendingPrefill | null;
  onConsumePrefill: () => void;
  onOpenMcpPage: () => void;
  onOpenRightTasks: () => void;
  onNotify: (msg: string) => void;
}

const SUGGESTION_CARDS: {
  id: string;
  title: string;
  action: 'send' | 'fill-worker';
  promptText: string;
  icon: React.ComponentType<{className?: string; strokeWidth?: number}>;
}[] = [
  {
    id: 'sug-health',
    title: 'Cek health komponen',
    action: 'send',
    promptText: 'Cek health komponen',
    icon: Activity,
  },
  {
    id: 'sug-task',
    title: 'Buat tugas untuk worker',
    action: 'fill-worker',
    promptText: 'tugaskan Produksi: ',
    icon: Plus,
  },
  {
    id: 'sug-worker',
    title: 'Lihat status worker',
    action: 'send',
    promptText: 'Lihat status worker',
    icon: Bot,
  },
  {
    id: 'sug-mcp',
    title: 'Status MCP dan Mode Flow',
    action: 'send',
    promptText: 'Status MCP dan Mode Flow',
    icon: Workflow,
  },
];

const REASONING_OPTIONS: {
  id: ReasoningModeId;
  chipLabel: string;
  label: string;
  sub: string;
  blocked: boolean;
}[] = [
  {
    id: 'local',
    chipLabel: 'Lokal · Rp0',
    label: 'Lokal saja — routing + policy deterministik, Rp0',
    sub: 'Data tetap lokal di browser tanpa API eksternal',
    blocked: false,
  },
  {
    id: 'standard',
    chipLabel: 'Lokal · Rp0',
    label: 'Reasoning standar',
    sub: 'BLOCKED_NEEDS_BIG_MODEL — membutuhkan model bahasa besar',
    blocked: true,
  },
  {
    id: 'large',
    chipLabel: 'Lokal · Rp0',
    label: 'Reasoning lebih besar',
    sub: 'BLOCKED_NEEDS_BIG_MODEL — backend model besar belum terhubung',
    blocked: true,
  },
];

function getReplySummary(msg: ChatMessage): string {
  if (msg.summary) return msg.summary;
  if (msg.routing) {
    return `${msg.routing.tier} · ${msg.routing.decision} — ${msg.routing.reason}`;
  }
  const firstPara = msg.content.split('\n').map((s) => s.trim()).find(Boolean) || '';
  return firstPara.length > 150 ? `${firstPara.slice(0, 150)}…` : firstPara;
}

function getReplyDetail(msg: ChatMessage): {
  kvRows: {key: string; value: string}[];
  body: string;
} {
  const lines = msg.content.split('\n');
  const kvRows: {key: string; value: string}[] = [];
  const bodyLines: string[] = [];

  for (const line of lines) {
    if (
      /^(Keputusan rute|Kode policy|Target|Alasan|Keputusan|Judul tugas|Status awal):/.test(
        line,
      )
    ) {
      const idx = line.indexOf(':');
      kvRows.push({
        key: line.slice(0, idx).trim(),
        value: line.slice(idx + 1).trim(),
      });
    } else if (line.startsWith('Catatan kejujuran:')) {
      continue;
    } else {
      bodyLines.push(line);
    }
  }
  return {kvRows, body: bodyLines.join('\n').trim()};
}

function copyTextSafe(text: string): Promise<boolean> {
  if (navigator.clipboard?.writeText) {
    return navigator.clipboard
      .writeText(text)
      .then(() => true)
      .catch(() => fallbackCopy(text));
  }
  return Promise.resolve(fallbackCopy(text));
}

function fallbackCopy(text: string): boolean {
  try {
    const area = document.createElement('textarea');
    area.value = text;
    area.style.position = 'fixed';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(area);
    return ok;
  } catch {
    return false;
  }
}

function useIsDesktop(): boolean {
  const [isDesktop, setIsDesktop] = useState(() =>
    typeof window !== 'undefined' ? window.innerWidth >= 768 : true,
  );
  useEffect(() => {
    const mq = window.matchMedia('(min-width: 768px)');
    const onChange = (e: MediaQueryListEvent) => setIsDesktop(e.matches);
    setIsDesktop(mq.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);
  return isDesktop;
}

export const ChatView: React.FC<ChatViewProps> = ({
  session,
  draft,
  onChangeDraft,
  draftSavedAt,
  isProcessing,
  workers,
  plugins,
  skills,
  reasoningMode,
  onChangeReasoningMode,
  onSendMessage,
  onRetryMessageSync,
  prefill,
  onConsumePrefill,
  onOpenMcpPage,
  onOpenRightTasks,
  onNotify,
}) => {
  const isDesktop = useIsDesktop();
  const [mentions, setMentions] = useState<MentionItem[]>([]);
  const [attachments, setAttachments] = useState<AttachmentMeta[]>([]);
  const [plusMenuOpen, setPlusMenuOpen] = useState(false);
  const [mentionOpen, setMentionOpen] = useState(false);
  const [mentionFilter, setMentionFilter] = useState('');
  const [blockedBanner, setBlockedBanner] = useState<string | null>(null);
  const [reasoningOpen, setReasoningOpen] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const cameraInputRef = useRef<HTMLInputElement | null>(null);
  const photoInputRef = useRef<HTMLInputElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const plusWrapperRef = useRef<HTMLDivElement | null>(null);

  // Desktop autofocus when opening Chat or switching session
  useEffect(() => {
    if (isDesktop) {
      const id = window.requestAnimationFrame(() => textareaRef.current?.focus());
      return () => window.cancelAnimationFrame(id);
    }
  }, [isDesktop, session.id]);

  // Apply template prefills
  useEffect(() => {
    if (prefill && prefill.target === 'chat' && prefill.text) {
      onChangeDraft(prefill.text);
      onConsumePrefill();
      requestAnimationFrame(() => textareaRef.current?.focus());
    }
  }, [prefill, onConsumePrefill, onChangeDraft]);

  // Auto-resize up to 5 lines (~120px) then scroll internally
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    const next = Math.min(Math.max(el.scrollHeight, 44), 120);
    el.style.height = `${next}px`;
  }, [draft]);

  // Keep latest message visible above pinned composer
  useEffect(() => {
    bottomRef.current?.scrollIntoView({behavior: 'auto'});
  }, [session.messages.length, session.id, isProcessing]);

  // Close + menu on outside click or Escape
  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (
        plusMenuOpen &&
        plusWrapperRef.current &&
        !plusWrapperRef.current.contains(e.target as Node)
      ) {
        setPlusMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, [plusMenuOpen]);

  const mentionCatalog: MentionItem[] = useMemo(() => {
    const agentItems: MentionItem[] = workers.map((w) => ({
      id: `agent-${w.id}`,
      label: w.name,
      group: 'Agent AI',
      status: w.status,
      detail: w.isProjectAgent
        ? `Agent proyek · izin ${w.permission || 'Baca saja'}`
        : w.role,
    }));

    const mcpItems: MentionItem[] = plugins.map((p) => ({
      id: `mcp-${p.id}`,
      label: p.name,
      group: 'Plugin MCP',
      status: 'NOT VERIFIED',
      detail: p.enabled
        ? 'Aktif lokal · layanan VPS belum terhubung'
        : 'Nonaktif lokal · layanan VPS belum terhubung',
    }));

    const skillItems: MentionItem[] = skills.map((s) => ({
      id: `skill-${s.id}`,
      label: s.name,
      group: 'Skill',
      status: s.enabled ? 'aktif' : 'nonaktif',
      detail: s.description,
    }));

    return [...agentItems, ...mcpItems, ...skillItems];
  }, [workers, plugins, skills]);

  const groupedMentions = useMemo(() => {
    const q = mentionFilter.trim().toLowerCase();
    const filtered = q
      ? mentionCatalog.filter(
          (item) =>
            item.label.toLowerCase().includes(q) ||
            item.group.toLowerCase().includes(q) ||
            item.detail.toLowerCase().includes(q),
        )
      : mentionCatalog;

    const groups: {name: MentionGroup; items: MentionItem[]}[] = [
      {name: 'Agent AI', items: []},
      {name: 'Plugin MCP', items: []},
      {name: 'Skill', items: []},
    ];
    for (const item of filtered) {
      groups.find((g) => g.name === item.group)?.items.push(item);
    }
    return groups.filter((g) => g.items.length > 0);
  }, [mentionCatalog, mentionFilter]);

  const handleInputChange = (val: string) => {
    onChangeDraft(val);
    const atMatch = val.match(/(?:^|\s)@([^\s@]*)$/);
    if (atMatch) {
      setMentionOpen(true);
      setMentionFilter(atMatch[1] || '');
    } else {
      setMentionOpen(false);
      setMentionFilter('');
    }
  };

  const handlePickMention = (item: MentionItem) => {
    setMentions((prev) =>
      prev.some((m) => m.id === item.id) ? prev : [...prev, item],
    );
    onChangeDraft(
      draft.replace(/(?:^|\s)@[^\s@]*$/, (m) => (m.startsWith(' ') ? ' ' : '')),
    );
    setMentionOpen(false);
    setMentionFilter('');
    requestAnimationFrame(() => textareaRef.current?.focus());
  };

  const handleRemoveMention = (id: string) => {
    setMentions((prev) => prev.filter((m) => m.id !== id));
  };

  const handleImageAttach = (
    e: React.ChangeEvent<HTMLInputElement>,
    kind: 'kamera' | 'foto',
  ) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setAttachments((prev) => [
      ...prev,
      {
        id: makeId('att'),
        kind,
        name: file.name,
        sizeBytes: file.size,
        note: 'lokal, belum dianalisis model',
      },
    ]);
    setPlusMenuOpen(false);
  };

  const handleFileAttach = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    try {
      const text = await file.text();
      const analysis = analyzeLocalTextFile(text);
      setAttachments((prev) => [
        ...prev,
        {
          id: makeId('att'),
          kind: 'file',
          name: file.name,
          sizeBytes: file.size,
          note: 'teks dianalisis sebelum kirim',
          analysis,
        },
      ]);
      onNotify(`File "${file.name}" dianalisis lokal.`);
    } catch {
      setAttachments((prev) => [
        ...prev,
        {
          id: makeId('att'),
          kind: 'file',
          name: file.name,
          sizeBytes: file.size,
          note: 'lokal, gagal membaca isi teks',
        },
      ]);
      onNotify(`Gagal membaca isi teks "${file.name}".`);
    }
    setPlusMenuOpen(false);
  };

  const canSend =
    !isProcessing && (draft.trim().length > 0 || attachments.length > 0);

  const handleSubmit = () => {
    if (!canSend) return;
    onSendMessage({
      text: draft.trim(),
      mentions,
      attachments,
    });
    setMentions([]);
    setAttachments([]);
    setMentionOpen(false);
    setPlusMenuOpen(false);
    setBlockedBanner(null);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Escape') {
      if (mentionOpen || plusMenuOpen || reasoningOpen) {
        e.stopPropagation();
        setMentionOpen(false);
        setPlusMenuOpen(false);
        setReasoningOpen(false);
      }
      return;
    }
    // Desktop: Enter sends, Shift+Enter newline. Mobile: Enter always newline.
    if (isDesktop && e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const handleReasoningSelect = async (opt: (typeof REASONING_OPTIONS)[number]) => {
    if (opt.blocked) {
      onChangeReasoningMode('local');
      setReasoningOpen(false);
      const res = await requestBackendReasoning(opt.label);
      if (res.reachable && res.data?.message) {
        setBlockedBanner(
          `${opt.label}: ${res.data.message} Mode aktif tetap Lokal · Rp0.`,
        );
      } else {
        setBlockedBanner(
          `${opt.label}: ${HONEST_LABELS.bigModel}. Tidak dijalankan karena tidak ada backend model besar atau kunci API. Mode aktif tetap Lokal · Rp0.`,
        );
      }
      return;
    }
    onChangeReasoningMode('local');
    setBlockedBanner(null);
    setReasoningOpen(false);
  };

  const handleCopyReply = async (msg: ChatMessage) => {
    const ok = await copyTextSafe(msg.content);
    if (ok) {
      setCopiedId(msg.id);
      onNotify('Jawaban disalin ke papan klip.');
      window.setTimeout(() => {
        setCopiedId((cur) => (cur === msg.id ? null : cur));
      }, 2000);
    } else {
      onNotify('Gagal menyalin jawaban.');
    }
  };

  const currentReasoning =
    REASONING_OPTIONS.find((r) => r.id === reasoningMode) || REASONING_OPTIONS[0];

  const hasUserMessages = session.messages.some((m) => m.role === 'user');

  return (
    <div className="flex h-full min-h-0 flex-col bg-rusa-bg">
      {/* Hidden local file inputs (zero microphone / voice) */}
      <input
        ref={cameraInputRef}
        type="file"
        accept="image/*"
        capture="environment"
        onChange={(e) => handleImageAttach(e, 'kamera')}
        className="hidden"
        aria-hidden="true"
      />
      <input
        ref={photoInputRef}
        type="file"
        accept="image/*"
        onChange={(e) => handleImageAttach(e, 'foto')}
        className="hidden"
        aria-hidden="true"
      />
      <input
        ref={fileInputRef}
        type="file"
        accept=".txt,.md,.json,.csv,.ts,.tsx,.js,.jsx,.css,.html,.yaml,.yml,.log,text/*"
        onChange={handleFileAttach}
        className="hidden"
        aria-hidden="true"
      />

      {/* Scrollable conversation stream (max 720px centered) */}
      <div className="flex-1 overflow-y-auto px-4 md:px-6 pt-6 pb-6">
        <div className="mx-auto w-full max-w-[720px] space-y-6">
          {/* Welcome greeting & 4 equal-height suggestion cards */}
          <section className="space-y-4">
            <div className="space-y-2">
              <h1 className="text-[20px] font-semibold leading-[1.3] text-white">
                {hasUserMessages ? 'Percakapan RusaAi' : 'Ada yang ingin dikerjakan hari ini?'}
              </h1>
              <p className="max-w-[68ch] text-[15px] leading-[1.55] text-rusa-text-2">
                Chat utama menerima perintah, memecah tugas, menugaskan ke worker, lalu melaporkan secara lokal.
              </p>
            </div>

            {!hasUserMessages && (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 items-stretch">
                {SUGGESTION_CARDS.map((card) => {
                  const Icon = card.icon;
                  return (
                    <button
                      key={card.id}
                      type="button"
                      onClick={() => {
                        if (card.action === 'fill-worker') {
                          onChangeDraft(card.promptText);
                          onNotify('Lengkapi tugas setelah titik dua lalu tekan Kirim.');
                          requestAnimationFrame(() => textareaRef.current?.focus());
                        } else {
                          onSendMessage({
                            text: card.promptText,
                            mentions: [],
                            attachments: [],
                          });
                        }
                      }}
                      className="flex h-full min-h-[76px] items-center gap-3 rounded-[16px] border border-rusa-line bg-rusa-surface p-4 text-left hover:bg-rusa-surface-2 rusa-press rusa-transition"
                    >
                      <Icon
                        className="h-5 w-5 shrink-0 text-rusa-accent"
                        strokeWidth={1.75}
                      />
                      <span className="text-[13.5px] font-medium leading-[1.45] text-white">
                        {card.title}
                      </span>
                    </button>
                  );
                })}
              </div>
            )}
          </section>

          {/* Messages */}
          <section aria-label="Percakapan orchestrator" className="space-y-6">
            {session.messages.map((msg: ChatMessage) => {
              const isUser = msg.role === 'user';

              if (isUser) {
                return (
                  <article
                    key={msg.id}
                    className="flex flex-col items-end space-y-2 rusa-fade-in"
                  >
                    <div className="max-w-[80%] sm:max-w-[75%] rounded-[22px] bg-rusa-surface-2 px-4 py-3 text-white">
                      {msg.mentions && msg.mentions.length > 0 && (
                        <div className="mb-2 flex flex-wrap gap-2">
                          {msg.mentions.map((m) => (
                            <StatusChip
                              key={m.id}
                              label={`@${m.label}`}
                              tone="accent"
                            />
                          ))}
                        </div>
                      )}
                      <p className="whitespace-pre-wrap break-words text-[15px] leading-[1.55] text-white">
                        {msg.content}
                      </p>
                      {msg.attachments && msg.attachments.length > 0 && (
                        <div className="mt-3 space-y-2 border-t border-rusa-line pt-2 text-[12px] text-rusa-text-2">
                          {msg.attachments.map((att) => (
                            <div key={att.id} className="space-y-1">
                              <div className="truncate font-medium text-white">
                                {att.name} · {formatBytes(att.sizeBytes)}
                              </div>
                              <div>{att.note}</div>
                              {att.analysis && (
                                <div className="tabular-nums">
                                  {att.analysis.lines} baris · {att.analysis.words}{' '}
                                  kata ·{' '}
                                  {att.analysis.sensitiveMatches.length > 0
                                    ? `temuan: ${att.analysis.sensitiveMatches.join(', ')}`
                                    : 'bebas pola rahasia'}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                    <div className="flex flex-wrap items-center justify-end gap-2 px-2 text-[12px] text-rusa-text-2 tabular-nums">
                      <span>Anda · {formatJakartaShortTime(msg.timestamp)}</span>
                      {msg.syncState && (
                        <SyncBadge
                          state={msg.syncState}
                          errorText={msg.syncError}
                          onRetry={
                            onRetryMessageSync
                              ? () => onRetryMessageSync(session.id, msg.id)
                              : undefined
                          }
                        />
                      )}
                    </div>
                  </article>
                );
              }

              const summary = getReplySummary(msg);
              const detail = getReplyDetail(msg);
              const hasExpandableDetail =
                detail.kvRows.length > 0 ||
                (detail.body.length > 0 && detail.body !== summary);

              return (
                <article
                  key={msg.id}
                  className="flex flex-col space-y-3 rusa-fade-in"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        aria-hidden="true"
                        className="flex h-7 w-7 shrink-0 items-center justify-center rounded-[999px] bg-rusa-surface-2 text-[12px] font-semibold leading-none text-white"
                      >
                        R
                      </span>
                      <span className="text-[13.5px] font-semibold text-white">
                        RusaAi
                      </span>
                      <span className="text-[12px] text-rusa-text-2 tabular-nums">
                        {formatJakartaShortTime(msg.timestamp)}
                      </span>
                      {msg.routing && (
                        <StatusChip
                          label={`${msg.routing.tier} ${msg.routing.decision}`}
                          tone={msg.routing.decision === 'ALLOW' ? 'accent' : 'default'}
                        />
                      )}
                    </div>

                    <button
                      type="button"
                      onClick={() => handleCopyReply(msg)}
                      aria-label={copiedId === msg.id ? 'Jawaban tersalin' : 'Salin jawaban RusaAi'}
                      title={copiedId === msg.id ? 'Tersalin' : 'Salin jawaban'}
                      className="inline-flex min-h-[48px] md:min-h-[44px] items-center gap-2 rounded-[12px] px-3 text-[12px] text-rusa-text-2 hover:bg-rusa-surface hover:text-white rusa-press rusa-transition"
                    >
                      {copiedId === msg.id ? (
                        <>
                          <Check className="h-4 w-4 text-rusa-accent" strokeWidth={1.75} />
                          <span className="text-rusa-accent">Tersalin</span>
                        </>
                      ) : (
                        <>
                          <Copy className="h-4 w-4" strokeWidth={1.75} />
                          <span>Salin</span>
                        </>
                      )}
                    </button>
                  </div>

                  <div className="space-y-3 sm:pl-9">
                    {/* Concise 1-2 line summary first */}
                    <p className="text-[15px] leading-[1.55] text-white">
                      {summary}
                    </p>

                    {/* Structured scannable health / status list with explicit text chips */}
                    {msg.healthItems && msg.healthItems.length > 0 && (
                      <div className="divide-y divide-rusa-line border-t border-b border-rusa-line">
                        {msg.healthItems.map((item) => (
                          <div
                            key={item.name}
                            className="flex min-h-[48px] flex-col gap-1 py-3"
                          >
                            <div className="flex items-start justify-between gap-3">
                              <div className="min-w-0 flex-1 break-words text-[13.5px] font-semibold leading-[1.4] text-white">
                                {item.name}
                              </div>
                              <StatusChip
                                label={item.status}
                                tone={item.status === 'SIAP' ? 'accent' : 'default'}
                                dot={item.status === 'SIAP'}
                                className="shrink-0"
                              />
                            </div>
                            <p className="w-full break-words text-[12px] leading-[1.55] text-rusa-text-2">
                              {item.detail}
                            </p>
                          </div>
                        ))}
                      </div>
                    )}

                    {/* Collapsible full detail */}
                    {hasExpandableDetail && (
                      <details className="group">
                        <summary className="inline-flex min-h-[48px] md:min-h-[44px] cursor-pointer list-none items-center gap-2 rounded-[12px] px-2 text-[13.5px] font-medium text-rusa-accent hover:bg-rusa-surface rusa-transition">
                          <ChevronDown
                            className="h-4 w-4 transition-transform group-open:rotate-180"
                            strokeWidth={1.75}
                          />
                          <span className="group-open:hidden">Lihat detail</span>
                          <span className="hidden group-open:inline">Sembunyikan detail</span>
                        </summary>

                        <div className="mt-2 space-y-3 border-t border-rusa-line pt-3">
                          {detail.kvRows.length > 0 && (
                            <div className="overflow-x-auto">
                              <table className="w-full border-collapse text-[13.5px]">
                                <tbody className="divide-y divide-rusa-line">
                                  {detail.kvRows.map((row) => (
                                    <tr key={row.key}>
                                      <th
                                        scope="row"
                                        className="w-[140px] py-2 pr-4 text-left align-top font-semibold text-white"
                                      >
                                        {row.key}
                                      </th>
                                      <td className="py-2 text-left align-top leading-[1.55] text-rusa-text-2">
                                        {row.value}
                                      </td>
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            </div>
                          )}
                          {detail.body && (
                            <p className="whitespace-pre-wrap break-words text-[13.5px] leading-[1.6] text-rusa-text-2">
                              {detail.body}
                            </p>
                          )}
                        </div>
                      </details>
                    )}

                    {msg.taskCreatedId && (
                      <div>
                        <button
                          type="button"
                          onClick={onOpenRightTasks}
                          className="inline-flex min-h-[48px] md:min-h-[44px] items-center text-[13.5px] font-medium text-rusa-accent hover:opacity-85 rusa-transition"
                        >
                          Lihat tugas di Panel kerja
                        </button>
                      </div>
                    )}

                    {msg.sourceNote && (
                      <div className="flex flex-wrap items-center gap-3 text-[12px] text-rusa-text-2">
                        <span>{msg.sourceNote}</span>
                        {msg.syncState && (
                          <SyncBadge
                            state={msg.syncState}
                            errorText={msg.syncError}
                            onRetry={
                              onRetryMessageSync
                                ? () => onRetryMessageSync(session.id, msg.id)
                                : undefined
                            }
                          />
                        )}
                      </div>
                    )}
                  </div>
                </article>
              );
            })}

            {isProcessing && (
              <div
                role="status"
                aria-live="polite"
                className="flex items-center gap-3 sm:pl-9 text-[13.5px] text-rusa-text-2 rusa-fade-in"
              >
                <span
                  aria-hidden="true"
                  className="flex h-7 w-7 shrink-0 items-center justify-center rounded-[999px] bg-rusa-surface-2 text-[12px] font-semibold text-rusa-accent"
                >
                  R
                </span>
                <span>Memproses…</span>
              </div>
            )}

            <div ref={bottomRef} className="h-2" />
          </section>
        </div>
      </div>

      {/* Pinned composer with solid background and safe-area protection */}
      <div className="shrink-0 bg-rusa-bg px-4 md:px-6 pt-2 pb-3">
        <div className="relative mx-auto w-full max-w-[720px]">
          {/* Grouped @ mention picker */}
          {mentionOpen && (
            <div
              role="listbox"
              aria-label="Pilih mention Agent AI, Plugin MCP, atau Skill"
              className="mb-2 max-h-[260px] overflow-y-auto rounded-[16px] border border-rusa-line bg-rusa-surface-3 p-2"
            >
              <div className="flex items-center justify-between px-2 pb-1 text-[12px] text-rusa-text-2">
                <span>Pilih mention (@) — status jujur</span>
                <button
                  type="button"
                  onClick={() => setMentionOpen(false)}
                  aria-label="Tutup pemilih mention"
                  className="flex h-12 w-12 md:h-11 md:w-11 items-center justify-center rounded-[12px] text-rusa-text-2 hover:bg-rusa-surface hover:text-white rusa-press"
                >
                  <X className="h-5 w-5" strokeWidth={1.75} />
                </button>
              </div>
              {groupedMentions.length === 0 ? (
                <p className="px-3 py-3 text-[13.5px] text-rusa-text-2">
                  Tidak ada item cocok.
                </p>
              ) : (
                groupedMentions.map((group) => (
                  <div key={group.name} className="mb-2 last:mb-0">
                    <div className="px-3 py-1 text-[12px] font-medium uppercase tracking-[0.08em] text-rusa-text-2">
                      {group.name}
                    </div>
                    <div className="space-y-1">
                      {group.items.map((item) => (
                        <button
                          key={item.id}
                          type="button"
                          onClick={() => handlePickMention(item)}
                          className="flex min-h-[48px] md:min-h-[44px] w-full flex-col items-start justify-center rounded-[12px] px-3 py-2 text-left hover:bg-rusa-surface rusa-press rusa-transition"
                        >
                          <div className="flex w-full items-center justify-between gap-2">
                            <span className="truncate text-[13.5px] font-medium text-white">
                              @{item.label}
                            </span>
                            <StatusChip
                              label={item.status}
                              tone={
                                item.status === 'aktif' || item.status === 'siap'
                                  ? 'accent'
                                  : 'default'
                              }
                            />
                          </div>
                          <span className="mt-1 truncate max-w-full text-[12px] text-rusa-text-2">
                            {item.detail}
                          </span>
                        </button>
                      ))}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {/* Blocked model notice */}
          {blockedBanner && (
            <div
              role="status"
              className="mb-2 flex items-start gap-2 rounded-[16px] border border-rusa-line bg-rusa-surface p-3 text-[12px] leading-[1.5] text-rusa-text-2"
            >
              <AlertCircle
                className="mt-0.5 h-5 w-5 shrink-0 text-rusa-accent"
                strokeWidth={1.75}
              />
              <p className="flex-1">{blockedBanner}</p>
              <button
                type="button"
                onClick={() => setBlockedBanner(null)}
                aria-label="Tutup pemberitahuan"
                className="flex h-12 w-12 md:h-11 md:w-11 shrink-0 items-center justify-center rounded-[12px] text-rusa-text-2 hover:bg-rusa-surface-2 hover:text-white"
              >
                <X className="h-5 w-5" strokeWidth={1.75} />
              </button>
            </div>
          )}

          {/* Compact 2-row pill composer */}
          <div className="rusa-composer-shadow rounded-[22px] border border-rusa-line bg-rusa-surface p-3">
            {(mentions.length > 0 || attachments.length > 0) && (
              <div className="mb-2 flex flex-wrap gap-2">
                {mentions.map((m) => (
                  <span
                    key={m.id}
                    className="inline-flex min-h-[44px] items-center gap-1 rounded-[999px] border border-rusa-line bg-rusa-surface-3 pl-3 text-[12px] text-rusa-accent"
                  >
                    <span className="max-w-[180px] truncate">
                      @{m.label} · {m.status}
                    </span>
                    <button
                      type="button"
                      onClick={() => handleRemoveMention(m.id)}
                      aria-label={`Lepas mention ${m.label}`}
                      className="flex h-11 w-11 items-center justify-center rounded-[999px] text-rusa-text-2 hover:bg-rusa-surface-2 hover:text-white"
                    >
                      <X className="h-4 w-4" strokeWidth={1.75} />
                    </button>
                  </span>
                ))}
                {attachments.map((att) => (
                  <span
                    key={att.id}
                    className="inline-flex min-h-[44px] items-center gap-1 rounded-[999px] border border-rusa-line bg-rusa-surface-3 pl-3 text-[12px] text-white"
                  >
                    <span className="max-w-[180px] truncate">
                      {att.name} · {att.note}
                    </span>
                    <button
                      type="button"
                      onClick={() =>
                        setAttachments((prev) => prev.filter((a) => a.id !== att.id))
                      }
                      aria-label={`Hapus lampiran ${att.name}`}
                      className="flex h-11 w-11 items-center justify-center rounded-[999px] text-rusa-text-2 hover:bg-rusa-surface-2 hover:text-white"
                    >
                      <X className="h-4 w-4" strokeWidth={1.75} />
                    </button>
                  </span>
                ))}
              </div>
            )}

            {/* Row 1: textarea grows up to 5 lines (120px) then scrolls */}
            <textarea
              ref={textareaRef}
              value={draft}
              onChange={(e) => handleInputChange(e.target.value)}
              onKeyDown={handleKeyDown}
              rows={1}
              placeholder="Tanya RusaAi"
              aria-label="Tulis pesan untuk RusaAi"
              className="block min-h-[44px] max-h-[120px] w-full resize-none overflow-y-auto bg-transparent px-1 py-2 text-[15px] leading-[1.55] text-white placeholder:text-rusa-text-2 focus-visible:outline-none"
            />

            {/* Row 2: +, @, compact chip "Lokal · Rp0", and Kirim */}
            <div className="mt-2 flex items-center gap-2">
              <div ref={plusWrapperRef} className="relative shrink-0">
                <button
                  type="button"
                  onClick={() => {
                    setPlusMenuOpen((v) => !v);
                    setReasoningOpen(false);
                  }}
                  aria-label="Tambah lampiran atau opsi"
                  title="Tambah lampiran (Kamera, Foto, File, Plugin MCP)"
                  aria-expanded={plusMenuOpen}
                  className="flex h-12 w-12 md:h-11 md:w-11 items-center justify-center rounded-[999px] bg-rusa-surface-2 text-white hover:opacity-90 rusa-press rusa-transition"
                >
                  <Plus className="h-5 w-5" strokeWidth={1.75} />
                </button>

                {plusMenuOpen && (
                  <div
                    role="menu"
                    aria-label="Menu lampiran dan fitur lokal"
                    className="absolute bottom-14 left-0 z-30 w-[min(288px,calc(100vw-48px))] rounded-[16px] border border-rusa-line bg-rusa-surface-3 p-2 space-y-1"
                  >
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => cameraInputRef.current?.click()}
                      className="flex min-h-[48px] md:min-h-[44px] w-full items-start gap-3 rounded-[12px] px-3 py-2 text-left hover:bg-rusa-surface rusa-press rusa-transition"
                    >
                      <Camera className="mt-0.5 h-5 w-5 shrink-0 text-white" strokeWidth={1.75} />
                      <div className="min-w-0">
                        <div className="text-[13.5px] font-medium text-white">Kamera</div>
                        <div className="text-[12px] text-rusa-text-2">
                          lokal, belum dianalisis model
                        </div>
                      </div>
                    </button>

                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => photoInputRef.current?.click()}
                      className="flex min-h-[48px] md:min-h-[44px] w-full items-start gap-3 rounded-[12px] px-3 py-2 text-left hover:bg-rusa-surface rusa-press rusa-transition"
                    >
                      <ImageIcon className="mt-0.5 h-5 w-5 shrink-0 text-white" strokeWidth={1.75} />
                      <div className="min-w-0">
                        <div className="text-[13.5px] font-medium text-white">Foto</div>
                        <div className="text-[12px] text-rusa-text-2">
                          lokal, belum dianalisis model
                        </div>
                      </div>
                    </button>

                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => fileInputRef.current?.click()}
                      className="flex min-h-[48px] md:min-h-[44px] w-full items-start gap-3 rounded-[12px] px-3 py-2 text-left hover:bg-rusa-surface rusa-press rusa-transition"
                    >
                      <FileText className="mt-0.5 h-5 w-5 shrink-0 text-white" strokeWidth={1.75} />
                      <div className="min-w-0">
                        <div className="text-[13.5px] font-medium text-white">File</div>
                        <div className="text-[12px] text-rusa-text-2">
                          teks dianalisis sebelum kirim
                        </div>
                      </div>
                    </button>

                    <div className="my-1 border-t border-rusa-line" />

                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setPlusMenuOpen(false);
                        setMentionOpen(true);
                        setMentionFilter('mcp');
                      }}
                      className="flex min-h-[48px] md:min-h-[44px] w-full items-start gap-3 rounded-[12px] px-3 py-2 text-left hover:bg-rusa-surface rusa-press rusa-transition"
                    >
                      <Plug className="mt-0.5 h-5 w-5 shrink-0 text-white" strokeWidth={1.75} />
                      <div className="min-w-0">
                        <div className="text-[13.5px] font-medium text-white">Plugin MCP</div>
                        <div className="text-[12px] text-rusa-text-2">
                          NOT VERIFIED · layanan VPS
                        </div>
                      </div>
                    </button>

                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setPlusMenuOpen(false);
                        setBlockedBanner(
                          `Berpikir lebih keras membutuhkan model besar (${HONEST_LABELS.bigModel}). Tidak dijalankan pada mode lokal Rp0.`,
                        );
                      }}
                      className="flex min-h-[48px] md:min-h-[44px] w-full items-start gap-3 rounded-[12px] px-3 py-2 text-left hover:bg-rusa-surface rusa-press rusa-transition"
                    >
                      <Sparkles className="mt-0.5 h-5 w-5 shrink-0 text-rusa-text-2" strokeWidth={1.75} />
                      <div className="min-w-0">
                        <div className="text-[13.5px] font-medium text-white">
                          Berpikir lebih keras
                        </div>
                        <div className="text-[12px] text-rusa-text-2">
                          BLOCKED_NEEDS_BIG_MODEL
                        </div>
                      </div>
                    </button>
                  </div>
                )}
              </div>

              <button
                type="button"
                onClick={() => {
                  setMentionOpen((v) => !v);
                  setMentionFilter('');
                  setPlusMenuOpen(false);
                  setReasoningOpen(false);
                }}
                aria-label="Sebut Agent AI, Plugin MCP, atau Skill"
                title="Sebut (@) Agent AI, Plugin MCP, atau Skill"
                aria-expanded={mentionOpen}
                className={`flex h-12 w-12 md:h-11 md:w-11 shrink-0 items-center justify-center rounded-[999px] rusa-press rusa-transition ${
                  mentionOpen
                    ? 'border border-rusa-accent bg-rusa-surface-3 text-rusa-accent'
                    : 'bg-rusa-surface-2 text-white hover:opacity-90'
                }`}
              >
                <AtSign className="h-5 w-5" strokeWidth={1.75} />
              </button>

              {/* Compact model chip "Lokal · Rp0" */}
              <button
                type="button"
                onClick={() => {
                  setReasoningOpen((v) => !v);
                  setPlusMenuOpen(false);
                  setMentionOpen(false);
                }}
                aria-expanded={reasoningOpen}
                aria-label="Pilih model reasoning"
                title="Pilih model reasoning"
                className="flex h-12 md:h-11 min-w-0 items-center gap-2 rounded-[999px] border border-rusa-line bg-rusa-surface-3 px-3 text-[12px] font-medium text-white hover:bg-rusa-surface-2 rusa-press rusa-transition"
              >
                <Layers className="h-4 w-4 shrink-0 text-rusa-accent" strokeWidth={1.75} />
                <span className="truncate whitespace-nowrap">
                  {currentReasoning.chipLabel}
                </span>
              </button>

              <div className="flex-1" />

              <button
                type="button"
                onClick={handleSubmit}
                disabled={!canSend}
                aria-label={
                  isProcessing
                    ? 'Sedang memproses perintah'
                    : canSend
                      ? 'Kirim pesan'
                      : 'Tombol kirim nonaktif karena kolom pesan masih kosong'
                }
                title={
                  isProcessing
                    ? 'Memproses…'
                    : canSend
                      ? 'Kirim pesan'
                      : 'Tulis pesan terlebih dahulu untuk mengirim'
                }
                className={`flex h-12 w-12 md:h-11 md:w-11 shrink-0 items-center justify-center rounded-[999px] rusa-press rusa-transition ${
                  canSend
                    ? 'bg-white text-black hover:opacity-90'
                    : 'cursor-not-allowed bg-rusa-surface-2 text-rusa-text-2 opacity-60'
                }`}
              >
                <ArrowUp className="h-5 w-5" strokeWidth={2} />
              </button>
            </div>

            {reasoningOpen && (
              <div className="mt-3 space-y-1 rounded-[12px] border border-rusa-line bg-rusa-surface-3 p-2">
                {REASONING_OPTIONS.map((opt) => {
                  const selected = reasoningMode === opt.id && !opt.blocked;
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => handleReasoningSelect(opt)}
                      className={`flex min-h-[48px] md:min-h-[44px] w-full items-start justify-between gap-2 rounded-[12px] px-3 py-2 text-left rusa-press rusa-transition ${
                        selected
                          ? 'bg-rusa-surface-2 text-white'
                          : 'text-rusa-text-2 hover:bg-rusa-surface hover:text-white'
                      }`}
                    >
                      <div className="min-w-0">
                        <div className="text-[13.5px] font-medium text-white">
                          {opt.label}
                        </div>
                        <div className="text-[12px] text-rusa-text-2">{opt.sub}</div>
                      </div>
                      <StatusChip
                        label={opt.blocked ? 'BLOCKED' : 'Aktif'}
                        tone={opt.blocked ? 'default' : 'accent'}
                      />
                    </button>
                  );
                })}
                <div className="px-3 text-[12px] text-rusa-text-2">
                  Status MCP tersedia di{' '}
                  <button
                    type="button"
                    onClick={onOpenMcpPage}
                    className="inline-flex min-h-[44px] items-center text-rusa-accent hover:opacity-85"
                  >
                    halaman Plugin MCP
                  </button>
                  .
                </div>
              </div>
            )}
          </div>

          {/* Single-line hint on desktop only; hidden on mobile */}
          <div className="mt-2 hidden md:flex items-center justify-between gap-2 px-1 text-[12px] text-rusa-text-2">
            <span className="truncate">
              {canSend
                ? 'Enter kirim · Shift+Enter baris baru · Ctrl/Cmd+K pencarian'
                : 'Kirim nonaktif saat kosong · Enter kirim · Shift+Enter baris baru · Ctrl/Cmd+K'}
            </span>
            {draft.trim().length > 0 && draftSavedAt && (
              <span className="shrink-0 text-rusa-text-2">Draft tersimpan</span>
            )}
          </div>
          {draft.trim().length > 0 && draftSavedAt && (
            <div className="mt-1 px-1 text-[12px] text-rusa-text-2 md:hidden">
              Draft tersimpan
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
