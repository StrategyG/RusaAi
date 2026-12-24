import type {
  PolicyResult,
  ProjectSource,
  RouteTier,
  RoutingResult,
  ScheduleItem,
  Worker,
} from '../types/rusa';

export const MAX_ACTIVE_WORKERS = 3;

export const HONEST_LABELS = {
  mcpRemote: 'NOT VERIFIED — layanan terpisah di VPS, belum terhubung',
  modeFlow: 'NOT VERIFIED — VPS Mode Flow belum terhubung',
  bigModel: 'BLOCKED_NEEDS_BIG_MODEL',
  localReplySource: 'routing + policy nyata · bukan model bahasa',
  workerNote: 'Worker = sub-chat lokal deterministik, bukan agent eksternal',
  qcNote: 'Handoff produksi wajib QC worker terpisah + bukti sebelum lolos',
  dashboardLimit:
    'Pemakaian lokal/pilot terkontrol — bukan klaim layak jual atau production-ready.',
  mcpExplain:
    'MCP terpisah dari RusaAi — UI ini hanya klien koneksi MCP eksternal, bukan server MCP tertanam',
  skillNote: 'Saklar adalah preferensi lokal RusaAi',
  scheduleNote: 'Jadwal hanya jalan selama aplikasi ini terbuka',
} as const;

export function formatJakartaTime(isoOrDate: string | Date): string {
  const date = typeof isoOrDate === 'string' ? new Date(isoOrDate) : isoOrDate;
  if (Number.isNaN(date.getTime())) return 'Waktu tidak valid';
  return new Intl.DateTimeFormat('id-ID', {
    timeZone: 'Asia/Jakarta',
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(date);
}

export function formatJakartaShortTime(isoOrDate: string | Date): string {
  const date = typeof isoOrDate === 'string' ? new Date(isoOrDate) : isoOrDate;
  if (Number.isNaN(date.getTime())) return '--:--';
  return (
    new Intl.DateTimeFormat('id-ID', {
      timeZone: 'Asia/Jakarta',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    }).format(date) + ' WIB'
  );
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function evaluatePolicy(actionInput: string, tool = ''): PolicyResult {
  const text = `${actionInput} ${tool}`.toLowerCase().trim();

  if (!text) {
    return {
      decision: 'DENY',
      reasonCode: 'POLICY_EMPTY_ACTION',
      reason: 'Aksi atau tool kosong; kebijakan gagal-tertutup (fail-closed) menolak input tanpa deskripsi.',
      gate: 'validasi-input',
    };
  }

  // Secret / .env read
  if (
    /\.env\b|baca\s+env|read\s+env|api[_ -]?key|private[_ -]?key|credential|password\s+prod|dump\s+secret|lihat\s+token/.test(
      text,
    )
  ) {
    return {
      decision: 'DENY',
      reasonCode: 'POLICY_DENY_ENV_READ',
      reason:
        'Akses ke .env, kunci API, token, atau rahasia produksi dilarang oleh policy lokal RusaAi.',
      gate: 'perlindungan-rahasia',
    };
  }

  // Push directly to main / force push
  if (
    /push\s+(ke\s+)?main|force\s+push|git\s+push.*main|merge\s+tanpa\s+review|commit\s+langsung\s+main/.test(
      text,
    )
  ) {
    return {
      decision: 'DENY',
      reasonCode: 'POLICY_DENY_MAIN_PUSH',
      reason:
        'Push langsung ke cabang main ditolak. Wajib lewat cabang kerja, tinjauan, dan persetujuan eksplisit.',
      gate: 'perlindungan-cabang',
    };
  }

  // Publish / deploy without approval
  if (
    /(publikasi|publish|deploy|rilis|release)\s+(tanpa\s+persetujuan|langsung|ke\s+prod)|tanpa\s+approval/.test(
      text,
    ) ||
    (/(publikasi|publish|deploy\s+prod)/.test(text) &&
      !/persetujuan|approval|draft|rencana/.test(text))
  ) {
    return {
      decision: 'DENY',
      reasonCode: 'POLICY_DENY_UNAPPROVED_PUBLISH',
      reason:
        'Publikasi atau rilis produksi tanpa persetujuan manusia ditolak oleh gerbang rilis.',
      gate: 'gerbang-publikasi',
    };
  }

  // Destructive production deletion
  if (/hapus\s+(produksi|database|db\s+prod|semua\s+data)|drop\s+table|rm\s+-rf/.test(text)) {
    return {
      decision: 'DENY',
      reasonCode: 'POLICY_DENY_DESTRUCTIVE',
      reason:
        'Perintah destruktif terhadap data atau lingkungan produksi ditolak oleh policy fail-closed.',
      gate: 'perlindungan-data',
    };
  }

  // External paid API / unverified big model execution
  if (
    /panggil\s+gemini|openai|anthropic|reasoning\s+(standar|lebih\s+besar)|model\s+besar|api\s+berbayar/.test(
      text,
    )
  ) {
    return {
      decision: 'DENY',
      reasonCode: 'BLOCKED_NEEDS_BIG_MODEL',
      reason:
        'Aksi ini membutuhkan model bahasa besar / API eksternal. Prototipe berjalan lokal Rp0 tanpa kunci API.',
      gate: 'gerbang-biaya',
    };
  }

  // Health checks
  if (/health|cek\s+status|status\s+komponen|ping\s+lokal|diagnos/.test(text)) {
    return {
      decision: 'ALLOW',
      reasonCode: 'POLICY_ALLOW_HEALTH',
      reason: 'Pemeriksaan health lokal bersifat baca-saja dan bebas risiko eksternal.',
      gate: 'baca-saja-lokal',
    };
  }

  // Read-only analysis / planning / drafting
  if (
    /analisis|analisa|audit|arsitektur|ringkas|rangkum|draft|rencana|cari|cek|template|jadwal|sumber/.test(
      text,
    )
  ) {
    return {
      decision: 'ALLOW',
      reasonCode: 'POLICY_ALLOW_LOCAL_ANALYSIS',
      reason: 'Operasi analisis/perencanaan lokal diizinkan tanpa akses eksternal.',
      gate: 'lokal-deterministik',
    };
  }

  return {
    decision: 'ALLOW',
    reasonCode: 'POLICY_ALLOW_SCOPED_LOCAL',
    reason:
      'Tidak melanggar aturan larangan lokal; eksekusi dibatasi di state browser (localStorage).',
    gate: 'lokal-terbatas',
  };
}

export function routeTask(input: string, tool = ''): RoutingResult {
  const clean = input.trim();
  const lower = `${clean} ${tool}`.toLowerCase();
  const policy = evaluatePolicy(clean, tool);

  if (policy.decision === 'DENY') {
    const isBigModel = policy.reasonCode === 'BLOCKED_NEEDS_BIG_MODEL';
    return {
      tier: isBigModel ? 'T3' : 'T4',
      decision: 'DENY',
      reasonCode: policy.reasonCode,
      reason: policy.reason,
      target: isBigModel ? 'Reasoning Besar (diblokir)' : 'Gerbang Policy (ditahan)',
      ruleMatched: policy.gate,
    };
  }

  // T0: Health checks & quick local status inspection
  if (/health|cek\s+status|status\s+komponen|cek\s+komponen|kesiapan/.test(lower)) {
    return {
      tier: 'T0',
      decision: 'ALLOW',
      reasonCode: policy.reasonCode,
      reason: 'Tugas pemeriksaan kesehatan komponen lokal deterministik tanpa perubahan data.',
      target: 'RusaAi Lokal (Pemeriksaan Health)',
      ruleMatched: 'aturan-t0-health',
    };
  }

  // T3: Architecture, security routing, complex handoff / QC review
  if (
    /arsitektur|keamanan|security|routing|policy|handoff|qc\b|audit|produksi/.test(
      lower,
    )
  ) {
    return {
      tier: 'T3',
      decision: 'ALLOW',
      reasonCode: policy.reasonCode,
      reason:
        'Tugas membutuhkan tinjauan terstruktur, pemisahan worker produsen/QC, dan pencatatan alasan.',
      target: 'Orchestrator + QC Worker Terpisah',
      ruleMatched: 'aturan-t3-arsitektur-keamanan',
    };
  }

  // T2: Multi-step coordination, scheduling, project source work, worker assignment
  if (
    /tugaskan|worker|jadwal|terjadwal|proyek|sumber|koordinasi|pecah\s+tugas|handoff/.test(
      lower,
    )
  ) {
    return {
      tier: 'T2',
      decision: 'ALLOW',
      reasonCode: policy.reasonCode,
      reason:
        'Tugas melibatkan delegasi ke worker sub-chat atau pembaruan state lokal lintas panel.',
      target: 'Orchestrator / Antrean Worker',
      ruleMatched: 'aturan-t2-koordinasi',
    };
  }

  // T1: Default light local task
  const tier: RouteTier = 'T1';
  return {
    tier,
    decision: 'ALLOW',
    reasonCode: policy.reasonCode,
    reason:
      'Tugas teks/ringkasan lokal ringan; ditangani aturan deterministik tanpa memanggil model bahasa.',
    target: 'RusaAi Lokal (Sub-rule T1)',
    ruleMatched: 'aturan-t1-default',
  };
}

export interface ParsedAssignCommand {
  isCommand: boolean;
  workerQuery: string;
  taskText: string;
}

export function parseAssignCommand(text: string): ParsedAssignCommand {
  const match = text.trim().match(/^tugaskan\s+([^:]+):\s*(.+)$/is);
  if (!match) {
    return {isCommand: false, workerQuery: '', taskText: ''};
  }
  return {
    isCommand: true,
    workerQuery: match[1].trim(),
    taskText: match[2].trim(),
  };
}

export function isProductionTask(text: string, workerName = ''): boolean {
  return /produksi|handoff|rilis|deploy|publish|publikasi|qc/i.test(
    `${text} ${workerName}`,
  );
}

export function analyzeLocalTextFile(content: string): {
  lines: number;
  words: number;
  chars: number;
  sensitiveMatches: string[];
  preview: string;
} {
  const lines = content === '' ? 0 : content.split(/\r?\n/).length;
  const trimmed = content.trim();
  const words = trimmed ? trimmed.split(/\s+/).length : 0;
  const chars = content.length;

  const patterns: {label: string; regex: RegExp}[] = [
    {label: '.env / variabel rahasia', regex: /\.env\b|GEMINI_API_KEY|OPENAI_API_KEY/i},
    {label: 'kata kunci api_key / token', regex: /api[_ -]?key|access[_ -]?token|bearer\s+[a-z0-9._-]+/i},
    {label: 'kata kunci secret / password', regex: /secret[_ -]?key|password\s*[:=]/i},
    {label: 'private key PEM', regex: /BEGIN\s+(RSA|EC|PRIVATE)\s+KEY/i},
  ];

  const sensitiveMatches = patterns
    .filter((p) => p.regex.test(content))
    .map((p) => p.label);

  const preview = content.slice(0, 240) + (content.length > 240 ? '…' : '');
  return {lines, words, chars, sensitiveMatches, preview};
}

export function buildLocalAssistantReply(params: {
  userText: string;
  routing: RoutingResult;
  workers: Worker[];
  activeCount: number;
  attachmentSummary?: string;
  mentionSummary?: string;
}): string {
  const {userText, routing, workers, activeCount, attachmentSummary, mentionSummary} =
    params;
  const lines: string[] = [];

  lines.push(`Keputusan rute: ${routing.tier} · ${routing.decision}`);
  lines.push(`Kode policy: ${routing.reasonCode} (${routing.ruleMatched})`);
  lines.push(`Target: ${routing.target}`);
  lines.push(`Alasan: ${routing.reason}`);

  if (routing.decision === 'DENY') {
    lines.push('');
    lines.push(
      'Tindakan ditahan secara lokal. Tidak ada eksekusi eksternal, push, publikasi, atau pembacaan rahasia yang dilakukan.',
    );
  } else if (routing.tier === 'T0') {
    const readyCount = workers.filter((w) => w.status === 'siap').length;
    lines.push('');
    lines.push('Ringkasan health komponen lokal:');
    lines.push('- RusaAi lokal: SIAP (localStorage aktif, Rp0)');
    lines.push(
      `- Worker sub-chat: ${workers.length} terdaftar · ${activeCount}/${MAX_ACTIVE_WORKERS} aktif · ${readyCount} siap`,
    );
    lines.push(`- Verity MCP: ${HONEST_LABELS.mcpRemote}`);
    lines.push(`- Zero-Cost Studio MCP: ${HONEST_LABELS.mcpRemote}`);
    lines.push(`- Mode Flow: ${HONEST_LABELS.modeFlow}`);
    lines.push(`- Reasoning model besar: ${HONEST_LABELS.bigModel}`);
  } else if (routing.tier === 'T3') {
    lines.push('');
    lines.push('Rencana pemeriksaan deterministik:');
    lines.push('1. Pisahkan tugas baca-saja dari operasi tulis atau rilis.');
    lines.push('2. Pastikan rahasia (.env/token/key) tetap diblokir pada gerbang policy.');
    lines.push(
      '3. Jika masuk jalur handoff produksi, wajib ditinjau oleh worker QC terpisah disertai bukti.',
    );
  } else {
    lines.push('');
    lines.push(
      `Perintah dicatat secara lokal untuk "${userText.slice(0, 120)}${userText.length > 120 ? '…' : ''}". Gunakan format "tugaskan Produksi: <tugas>" jika ingin membuat tugas worker.`,
    );
  }

  if (mentionSummary) {
    lines.push('');
    lines.push(`Referensi mention: ${mentionSummary}`);
  }

  if (attachmentSummary) {
    lines.push('');
    lines.push(`Lampiran: ${attachmentSummary}`);
  }

  lines.push('');
  lines.push(`Catatan kejujuran: ${HONEST_LABELS.localReplySource}.`);

  return lines.join('\n');
}

const STOPWORDS_ID = new Set([
  'yang',
  'dan',
  'di',
  'ke',
  'dari',
  'untuk',
  'pada',
  'dengan',
  'ini',
  'itu',
  'adalah',
  'apa',
  'bagaimana',
  'siapa',
  'kapan',
  'dimana',
  'mana',
  'tidak',
  'bukan',
  'ada',
  'saja',
  'akan',
  'bisa',
  'atau',
  'jika',
  'tentang',
  'sumber',
  'proyek',
]);

export function queryProjectSources(
  question: string,
  sources: ProjectSource[],
): {answer: string; citedSources: string[]} {
  if (sources.length === 0) {
    return {
      answer:
        'tidak ditemukan di sumber proyek ini — belum ada sumber teks lokal yang ditambahkan.',
      citedSources: [],
    };
  }

  const tokens = question
    .toLowerCase()
    .replace(/[^a-z0-9\s_-]/gi, ' ')
    .split(/\s+/)
    .filter((t) => t.length >= 2 && !STOPWORDS_ID.has(t));

  if (tokens.length === 0) {
    return {
      answer:
        'tidak ditemukan di sumber proyek ini — mohon masukkan kata kunci yang lebih spesifik.',
      citedSources: [],
    };
  }

  const matches: {source: ProjectSource; score: number; snippet: string}[] = [];

  for (const source of sources) {
    const sentences = source.content
      .split(/(?<=[.!?\n])\s+/)
      .map((s) => s.trim())
      .filter(Boolean);

    let bestScore = 0;
    let bestSentence = '';

    for (const sentence of sentences) {
      const lowerSentence = sentence.toLowerCase();
      let score = 0;
      for (const token of tokens) {
        if (lowerSentence.includes(token)) score += 1;
      }
      if (score > bestScore) {
        bestScore = score;
        bestSentence = sentence;
      }
    }

    const titleLower = source.title.toLowerCase();
    for (const token of tokens) {
      if (titleLower.includes(token)) bestScore += 0.5;
    }

    if (bestScore > 0) {
      matches.push({
        source,
        score: bestScore,
        snippet:
          bestSentence || source.content.slice(0, 180) + (source.content.length > 180 ? '…' : ''),
      });
    }
  }

  if (matches.length === 0) {
    return {
      answer:
        'tidak ditemukan di sumber proyek ini (pencarian lokal hanya memeriksa sumber yang terlampir pada proyek aktif).',
      citedSources: [],
    };
  }

  matches.sort((a, b) => b.score - a.score);
  const top = matches.slice(0, 3);
  const citedSources = top.map((m) => m.source.title);

  const lines = [
    `Ditemukan kecocokan di ${top.length} sumber proyek ini (pencarian kata kunci deterministik lokal, bukan model bahasa):`,
    '',
  ];
  for (const m of top) {
    lines.push(`• [${m.source.title}]: "${m.snippet}"`);
  }

  return {
    answer: lines.join('\n'),
    citedSources,
  };
}

export function getJakartaTimestampForSchedule(
  startDate: string,
  startTime: string,
): Date {
  // Asia/Jakarta is permanently UTC+07:00
  return new Date(`${startDate}T${startTime}:00+07:00`);
}

export function computeNextRun(schedule: ScheduleItem, now = new Date()): Date | null {
  if (!schedule.startDate || !schedule.startTime) return null;
  const start = getJakartaTimestampForSchedule(schedule.startDate, schedule.startTime);
  if (Number.isNaN(start.getTime())) return null;

  if (schedule.recurrence === 'sekali') {
    return start;
  }

  const stepMs =
    schedule.recurrence === 'harian'
      ? 24 * 60 * 60 * 1000
      : 7 * 24 * 60 * 60 * 1000;

  let candidate = start.getTime();
  while (candidate < now.getTime()) {
    candidate += stepMs;
  }
  return new Date(candidate);
}

export function getTodayJakartaDateInput(): string {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Jakarta',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date());
  return parts;
}

export function getNextHourJakartaTimeInput(): string {
  const now = new Date(Date.now() + 60 * 60 * 1000);
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Jakarta',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(now);
  return parts;
}
