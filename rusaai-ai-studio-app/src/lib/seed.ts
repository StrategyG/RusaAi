import type {RusaAppState} from '../types/rusa';
import {
  getNextHourJakartaTimeInput,
  getTodayJakartaDateInput,
  HONEST_LABELS,
} from './engine';

export function createInitialState(): RusaAppState {
  const now = new Date().toISOString();
  const today = getTodayJakartaDateInput();
  const nextHour = getNextHourJakartaTimeInput();

  return {
    version: 1,
    activeSessionId: 'session-welcome',
    drafts: {},
    sessions: [
      {
        id: 'session-welcome',
        title: 'Orchestrator Utama',
        createdAt: now,
        updatedAt: now,
        messages: [
          {
            id: 'msg-init-1',
            role: 'assistant',
            timestamp: now,
            content:
              'Selamat datang di RusaAi lokal. Chat utama menerima perintah, memecah tugas, menugaskan ke worker, mengumpulkan handoff, lalu melaporkan.\n\nStatus penting: tidak ada Gemini API, kunci API, backend, atau layanan VPS yang terhubung pada prototipe ini. Semua jawaban memakai routing dan policy deterministik lokal di browser.',
            sourceNote: HONEST_LABELS.localReplySource,
          },
        ],
      },
    ],
    workers: [
      {
        id: 'worker-produksi',
        name: 'Produksi',
        role: 'Worker Produksi',
        charter:
          'Menjalankan eksekusi tugas lokal terstruktur dan menyiapkan paket handoff untuk ditinjau QC terpisah.',
        status: 'siap',
        statusReason: 'Menunggu perintah dari orchestrator (0 tugas berjalan).',
        createdAt: now,
      },
      {
        id: 'worker-qc',
        name: 'QC Independen',
        role: 'Quality Control',
        charter:
          'Memeriksa handoff produksi secara independen dan memverifikasi bukti sebelum meloloskan hasil.',
        status: 'siap',
        statusReason: 'Siap memeriksa handoff dari worker lain.',
        createdAt: now,
      },
      {
        id: 'worker-riset',
        name: 'Riset Lokal',
        role: 'Analisis & Dokumentasi',
        charter:
          'Menyusun ringkasan arsitektur, aturan routing, dan catatan sumber proyek secara baca-saja.',
        status: 'menunggu',
        statusReason: 'Menunggu konteks atau sumber proyek tambahan.',
        createdAt: now,
      },
    ],
    tasks: [
      {
        id: 'task-seed-1',
        title: 'Verifikasi baseline health komponen lokal',
        workerId: 'worker-produksi',
        workerName: 'Produksi',
        status: 'completed',
        reason: 'Selesai: pemeriksaan health lokal T0 bersifat baca-saja.',
        tier: 'T0',
        decision: 'ALLOW',
        isProductionHandoff: true,
        qcStatus: 'menunggu-qc',
        createdAt: now,
        updatedAt: now,
        transitions: [
          {
            at: now,
            from: 'baru',
            to: 'queued',
            reason: 'Dibuat sebagai contoh baseline handoff produksi lokal.',
          },
          {
            at: now,
            from: 'queued',
            to: 'completed',
            reason: 'Pemeriksaan T0 selesai; menunggu QC worker terpisah + bukti.',
          },
        ],
      },
    ],
    plugins: [
      {
        id: 'mcp-verity',
        name: 'Verity MCP',
        description:
          'Klien koneksi eksternal untuk verifikasi lintas-layanan yang berjalan terpisah di VPS.',
        endpointNote: 'Layanan terpisah di VPS — belum terhubung ke UI lokal ini.',
        enabled: false,
        verificationStatus: 'NOT VERIFIED',
        lastProbeNote: 'Nonaktif lokal — probe dilewati.',
      },
      {
        id: 'mcp-zero-cost',
        name: 'Zero-Cost Studio MCP',
        description:
          'Klien koneksi eksternal untuk automasi studio hemat biaya di VPS terpisah.',
        endpointNote: 'Layanan terpisah di VPS — belum terhubung ke UI lokal ini.',
        enabled: false,
        verificationStatus: 'NOT VERIFIED',
        lastProbeNote: 'Nonaktif lokal — probe dilewati.',
      },
    ],
    skills: [
      {
        id: 'skill-routing',
        name: 'Routing Deterministik',
        description: 'Mengklasifikasikan perintah ke tier T0–T4 tanpa model bahasa.',
        category: 'Inti',
        enabled: true,
      },
      {
        id: 'skill-policy',
        name: 'Gerbang Policy Fail-Closed',
        description:
          'Menolak push ke main, publikasi tanpa persetujuan, dan pembacaan file .env.',
        category: 'Keamanan',
        enabled: true,
      },
      {
        id: 'skill-handoff-qc',
        name: 'Pemisahan Produsen & QC',
        description:
          'Melarang worker meloloskan hasil produksinya sendiri tanpa worker QC dan bukti.',
        category: 'Kualitas',
        enabled: true,
      },
      {
        id: 'skill-file-scan',
        name: 'Pemeriksaan Teks Lokal',
        description:
          'Menghitung baris, kata, dan pola rahasia sederhana pada lampiran file teks sebelum kirim.',
        category: 'Lokal',
        enabled: true,
      },
      {
        id: 'skill-project-cite',
        name: 'Sitasi Sumber Proyek',
        description:
          'Menjawab pertanyaan proyek hanya dari teks sumber proyek aktif dengan rujukan eksplisit.',
        category: 'Proyek',
        enabled: true,
      },
      {
        id: 'skill-jadwal-wib',
        name: 'Penjadwalan Asia/Jakarta',
        description:
          'Menghitung jadwal berikut dalam zona waktu WIB selama aplikasi terbuka.',
        category: 'Otomasi',
        enabled: false,
      },
    ],
    projects: [
      {
        id: 'proj-pilot',
        name: 'Pilot Orchestrator Lokal',
        instructions:
          'Ruang kerja terisolasi untuk menyimpan catatan kebijakan routing dan bukti pemeriksaan lokal.',
        createdAt: now,
        sources: [
          {
            id: 'src-routing-note',
            title: 'Catatan Routing & Policy v1',
            content:
              'Tier T0 dipakai untuk cek health komponen lokal yang bersifat baca-saja dan selalu ALLOW. Operasi seperti baca .env, push ke main, atau publikasi tanpa persetujuan diklasifikasikan T4 dan DENY. Handoff produksi wajib diperiksa oleh worker QC terpisah dengan bukti sebelum status menjadi lolos.',
            addedAt: now,
          },
          {
            id: 'src-vps-note',
            title: 'Batas Integrasi VPS',
            content:
              'Verity MCP dan Zero-Cost Studio MCP berjalan sebagai layanan terpisah di VPS dan berstatus NOT VERIFIED sampai koneksi nyata diverifikasi. Mode Flow juga membutuhkan VPS Mode Flow sendiri.',
            addedAt: now,
          },
        ],
        queries: [],
      },
    ],
    activeProjectId: 'proj-pilot',
    schedules: [
      {
        id: 'sched-health-daily',
        name: 'Cek health harian lokal',
        command: 'cek health komponen',
        target: 'Orchestrator',
        startDate: today,
        startTime: nextHour,
        recurrence: 'harian',
        active: false,
        status: 'jeda',
        createdAt: now,
        lastRunNote: 'Belum dijalankan (status awal jeda).',
      },
    ],
    settings: {
      density: 'comfortable',
      motion: 'smooth',
      textSize: 'medium',
      panelDefaultOpen: 'closed',
      reasoningMode: 'local',
      flowMode: 'lokal',
    },
  };
}

export const TEMPLATES_LIBRARY = [
  {
    id: 'tpl-tugas-health',
    category: 'Tugas' as const,
    title: 'Cek health komponen lokal',
    description: 'Mengisi perintah T0 untuk memeriksa kesiapan komponen di browser.',
    payload: 'cek health komponen',
  },
  {
    id: 'tpl-tugas-assign',
    category: 'Tugas' as const,
    title: 'Tugaskan audit ke Produksi',
    description: 'Mengisi perintah penugasan terstruktur ke worker Produksi.',
    payload: 'tugaskan Produksi: audit daftar aturan policy lokal dan siapkan handoff',
  },
  {
    id: 'tpl-prompt-arsitektur',
    category: 'Prompt' as const,
    title: 'Analisis arsitektur routing keamanan',
    description: 'Memeriksa alur T0–T4 dan gerbang policy fail-closed tanpa eksekusi.',
    payload: 'analisis arsitektur routing keamanan',
  },
  {
    id: 'tpl-prompt-gate',
    category: 'Prompt' as const,
    title: 'Uji tolak publikasi tanpa persetujuan',
    description: 'Contoh uji gerbang policy — akan ditolak (DENY), tidak melewati gerbang.',
    payload: 'publikasi tanpa persetujuan ke produksi',
  },
  {
    id: 'tpl-worker-qc',
    category: 'Worker' as const,
    title: 'Template worker QC rilis',
    description: 'Mengisi form pembuatan worker QC independen tanpa auto-buat.',
    payload: 'Memeriksa kelengkapan bukti, kode alasan policy, dan pemisahan produsen/QC sebelum lolos.',
    meta: {
      workerName: 'QC Rilis',
      workerRole: 'Pemeriksa Independen',
    },
  },
  {
    id: 'tpl-worker-arsitek',
    category: 'Worker' as const,
    title: 'Template worker Arsitektur',
    description: 'Mengisi form worker analisis dokumen dan pemecahan tugas.',
    payload: 'Memecah permintaan kompleks menjadi sub-tugas lokal T0–T3 dengan batasan jelas.',
    meta: {
      workerName: 'Arsitektur',
      workerRole: 'Perencana Lokal',
    },
  },
  {
    id: 'tpl-jadwal-harian',
    category: 'Jadwal' as const,
    title: 'Jadwal cek health harian',
    description: 'Mengisi form jadwal WIB harian; aktif hanya selama aplikasi terbuka.',
    payload: 'cek health komponen',
    meta: {
      scheduleTarget: 'Orchestrator',
      recurrence: 'harian' as const,
    },
  },
  {
    id: 'tpl-proyek-audit',
    category: 'Proyek' as const,
    title: 'Ruang Proyek Audit Policy',
    description: 'Mengisi form proyek terisolasi untuk catatan kebijakan internal.',
    payload:
      'Jawab hanya dari sumber teks yang diunggah di proyek ini. Jika tidak ada bukti, nyatakan tidak ditemukan.',
    meta: {
      projectName: 'Audit Policy Lokal',
    },
  },
];
