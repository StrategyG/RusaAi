# Audit Tombol RusaAi — UI webapp

Tanggal audit: 23 Des 2026. Cakupan: `webapp/static/index.html` (77 tombol
statis), `webapp/static/app.js` (38 situs pembuatan tombol dinamis + 2 saklar
checkbox), endpoint `webapp/server.py`. Tanpa commit/push.

Status yang dipakai:

- **Berfungsi (API)** — handler memanggil endpoint nyata di `server.py`.
- **Berfungsi (lokal)** — aksi nyata di browser (navigasi, localStorage,
  clipboard, unduh, lampiran lokal).
- **Mengisi form** — hanya mengisi composer/form; tidak menjalankan apa pun
  (label di UI menyatakan itu).
- **Nonaktif-jujur** — disabled dengan alasan tampil, atau pilihan tersimpan
  tetapi eksekusi backend terblokir dan dinyatakan apa adanya di UI/jawaban.

Bukti tes utama: `tests/test_webapp_buttons.py` (handler semua tombol statis
+ dinamis, grup `data-*`, endpoint JS ⊆ route server, navigasi semua panel,
alasan disabled, policy-remote/model besar/Mode Flow jujur) dan
`tests/test_webapp_ui.py` (reasoning di dalam composer, tanpa voice/mic,
batas statis). Endpoint per fitur juga diuji file tes fiturnya
(`test_webapp_chat/projects/templates/schedules/workers/flow/mentions.py`).
Perilaku klik browser nyata (kamera, clipboard, share) NOT VERIFIED di VM ini.

## Tombol mati/palsu yang ditemukan dan diperbaiki

| # | Cacat | Perbaikan |
|---|---|---|
| 1 | Tab Mode Flow/Template/Proyek tidak pernah tampil: handler tab hanya menyembunyikan 6 dari 9 panel dan tidak pernah meng-unhide ketiganya; panel lain bertumpuk karena `display:grid` mengalahkan `[hidden]` | Satu `showTab()`/`PANELS` (9 panel) untuk tab, menu, nav bawah; CSS `[hidden]{display:none!important}` |
| 2 | Navigasi desktop hilang: `.tabs{display:none}` dan nav bawah disembunyikan ≥901px, jadi selain Chat tidak ada yang bisa dicapai | Tab atas selalu tampil (scroll-x), ditambah tab Terjadwal + Menu; nav bawah hanya layar kecil |
| 3 | `loadWorkers()` memakai variabel `pr` tak terdefinisi → ReferenceError; opsi agent proyek di panel Tugaskan tidak pernah dimuat | Fetch `/api/projects` lalu agent per proyek; `syncAssign()` sesudahnya |
| 4 | Target agent di panel Tugaskan dikirim sebagai `worker_id` ke endpoint worker (pasti gagal) | Target `agent:<proyek>:<agent>` ke `POST /api/projects/agents/assign`, hasil/penolakan ditampilkan di chat |
| 5 | Jadwal: proyek di-fetch tetapi opsi agent proyek tidak pernah ditambahkan ke pilihan tujuan | Opsi agent proyek ditambahkan di `loadSchedules()` |
| 6 | Enter saat pemilih mention terbuka memilih mention **dan** mengirim chat | Enter kirim hanya bila pemilih mention tertutup |
| 7 | `btn-manifest`/`btn-cost` tanpa disabled/try: kegagalan jaringan = klik terasa mati | Disabled saat jalan + hasil GAGAL tampil |
| 8 | Tombol dinamis sebagian tanpa `type` (default submit di dalam form) | `el()` memberi `type="button"` ke semua tombol dinamis |
| 9 | Disabled tanpa alasan tampil: Tugaskan, Kirim proyek, Minta QC (alasan hanya tooltip) | Alasan teks tampil (`#assign-reason`, title Kirim, catatan QC) |
| 10 | CSS berlapis 4× `:root` dengan `var()` merujuk diri sendiri dan jarak acak | Ditulis ulang satu token set, skala `--s1..--s7`, satu kolom sejajar kiri |

## Tombol statis (77)

### Topbar & pengaturan (5)

| Tombol | Status | Handler → aksi | Bukti |
|---|---|---|---|
| `btn-settings` | Berfungsi (lokal) | Buka/tutup panel pengaturan, `aria-expanded` | test_webapp_buttons |
| `btn-refresh` | Berfungsi (API) | `GET /api/health` + `/api/info` (+ panel kanan bila terbuka) | test_webapp_buttons/ui |
| `btn-clear-history` | Berfungsi (lokal) | Konfirmasi → hapus riwayat localStorage | test_webapp_buttons |
| `btn-clear-feedback` | Berfungsi (lokal) | Hapus kunci `rusaai-feedback:*`, hitungan tampil | test_webapp_buttons |
| `btn-close-settings` | Berfungsi (lokal) | Tutup panel pengaturan | test_webapp_buttons |

### Tab atas (9) — semua lewat `showTab()`, panel lain disembunyikan

| Tombol | Status | Handler → aksi | Bukti |
|---|---|---|---|
| `data-tab=chat/dashboard/plugin/skill/flow/template/proyek/schedule/menu` | Berfungsi (lokal+API muat) | Tampil satu panel; muat data panel itu (`/api/plugins`, `/api/flow`, `/api/templates`, `/api/projects`, `/api/skills`, `/api/schedules`, health/info) | test_webapp_buttons (PANELS = semua `tab-*`, tiap panel punya tab) |

### Chat, sidebar, composer, panel kanan (21)

| Tombol | Status | Handler → aksi | Bukti |
|---|---|---|---|
| `btn-new-chat` | Berfungsi (lokal) | Percakapan baru di localStorage | test_webapp_buttons |
| `btn-new-worker` | Berfungsi (lokal) | Buka/tutup form worker | test_webapp_buttons |
| `btn-worker-save` (submit) | Berfungsi (API) | `POST /api/workers` | test_webapp_workers |
| `btn-sidebar` | Berfungsi (lokal) | Lipat sidebar (desktop) / laci (mobile) + scrim | test_webapp_buttons/ui |
| `btn-orchestrator` | Berfungsi (lokal) | Kembali ke chat orchestrator | test_webapp_buttons |
| `btn-right-panel` | Berfungsi (API) | Buka/tutup panel kanan, pilihan tersimpan, muat tugas/sumber/status | test_deploy_gate, test_webapp_buttons |
| `btn-right-refresh` | Berfungsi (API) | `GET /api/workers` + `/api/projects`(+detail) + `/api/health` | test_deploy_gate |
| `btn-assign` | Berfungsi (API); **disabled+alasan tampil** bila tugas/tujuan kosong | Worker → `POST /api/orchestrator/assign` + `/api/workers/process`; agent → `POST /api/projects/agents/assign` | test_webapp_buttons/workers/projects |
| `data-plus=camera/photo/file` | Berfungsi (lokal), **jujur terbatas**: label "belum dianalisis model / hanya nama dicatat" | Pemilih berkas, validasi jenis+ukuran, pratinjau lokal | test_webapp_buttons |
| `data-plus=plugin` | Berfungsi (lokal) | Pindah ke tab Plugin MCP | test_webapp_buttons |
| `data-plus=think` | **Nonaktif-jujur eksekusi**: memilih reasoning lebih besar; tanpa model besar jawaban `BLOCKED_NEEDS_BIG_MODEL` | `setReasoningLevel("lebih_besar")` tersimpan lokal | test_webapp_buttons/chat |
| `btn-attach-remove` | Berfungsi (lokal) | Lepas lampiran + revoke object URL | test_webapp_buttons |
| `btn-plus` | Berfungsi (lokal) | Buka/tutup menu lampiran | test_webapp_ui |
| `btn-reasoning` | Berfungsi (lokal) | Buka/tutup kotak model reasoning **di dalam composer** | test_webapp_ui/buttons |
| `data-reasoning-level=lokal` | Berfungsi | Routing+policy deterministik lokal, Rp0 | test_webapp_chat |
| `data-reasoning-level=standar/lebih_besar` | **Nonaktif-jujur eksekusi** tanpa env model besar: pilihan+anggaran token tersimpan, chat tetap lokal, status `BLOCKED_NEEDS_BIG_MODEL` tampil di menu dan jawaban | `POST /api/chat` dengan `reasoning_level` | test_webapp_buttons/chat |
| `btn-stop` | Berfungsi (lokal); tersembunyi sampai ada proses | `AbortController.abort()`, catatan jujur server mungkin tetap selesai | test_webapp_buttons |
| `btn-send` | Berfungsi (API); **disabled+alasan** bila pesan kosong/menunggu | `POST /api/chat` (atau pola `tugaskan Nama: ...`) | test_webapp_buttons/chat/ui |

### Skill (1) dan Dashboard (6)

| Tombol | Status | Handler → aksi | Bukti |
|---|---|---|---|
| `btn-skill-close` | Berfungsi (lokal) | Tutup detail skill | test_webapp_buttons |
| `btn-route` | Berfungsi (API) | `POST /api/route` | test_webapp_buttons |
| `btn-policy` | Berfungsi (API) | `POST /api/policy` lokal (uji) | test_webapp_buttons |
| `btn-policy-remote` | **Nonaktif-jujur tanpa endpoint MCP VPS**: probe/call nyata, hasil `NOT VERIFIED`/409/NONAKTIF tampil, bukan sukses palsu | `POST /api/policy-remote` | test_webapp_buttons/remote |
| `btn-manifest` | Berfungsi (API) | `GET /api/manifest`, disabled+ GAGAL tampil bila jaringan gagal | test_webapp_buttons |
| `btn-cost` | Berfungsi (API) | `GET /api/cost` | test_webapp_buttons |
| `btn-eval` | Berfungsi (API) | `POST /api/eval120` | test_webapp_buttons |

### Menu (8) dan nav bawah (4)

| Tombol | Status | Handler → aksi | Bukti |
|---|---|---|---|
| `data-go=template/proyek/plugin/skill/flow/dashboard/schedule` | Berfungsi (lokal+API muat) | `goTab()` ke panel tujuan | test_webapp_buttons |
| `data-go=worker` | Berfungsi (lokal) | Tab Chat + sidebar worker (laci di mobile) | test_webapp_buttons |
| `data-nav=chat/skill/menu` | Berfungsi (lokal+API muat) | `goTab()` | test_webapp_buttons/ui |
| `data-nav=worker` | Berfungsi (lokal) | Tab Chat + daftar worker | test_webapp_buttons/ui |

### Proyek (11)

| Tombol | Status | Handler → aksi | Bukti |
|---|---|---|---|
| `btn-project-save` (submit) | Berfungsi (API) | `POST /api/projects` atau `/api/projects/update` | test_webapp_projects |
| `btn-prj-cancel-edit` | Berfungsi (lokal); tersembunyi di luar mode ubah | Batal ubah proyek | test_webapp_buttons |
| `btn-project-close` | Berfungsi (lokal) | Tutup detail proyek | test_webapp_buttons |
| `btn-source-upload` | Berfungsi (API) | Pemilih berkas → `POST /api/projects/sources` (validasi ukuran/jenis) | test_webapp_projects |
| `btn-agent-suggest` | Berfungsi (API), usulan tidak dibuat sebelum disetujui | `POST /api/projects/agents/suggest` mengisi form | test_webapp_projects |
| `btn-agent-new` | Berfungsi (lokal) | Buka form agent kosong | test_webapp_buttons |
| `btn-agent-save` (submit) | Berfungsi (API) | `POST /api/projects/agents` | test_webapp_projects |
| `btn-project-chat-new` | Berfungsi (API) | `POST /api/projects/chats` | test_webapp_projects |
| `btn-project-search` | Berfungsi (API) | `GET /api/projects/search` | test_webapp_projects |
| `btn-project-summary` | Berfungsi (API) | `GET /api/projects/summary` | test_webapp_projects |
| `btn-project-send` | Berfungsi (API); **disabled+alasan** bila pertanyaan kosong | `POST /api/projects/chat` (+mention) | test_webapp_buttons/projects |

### Template (7)

| Tombol | Status | Handler → aksi | Bukti |
|---|---|---|---|
| `btn-template-close` | Berfungsi (lokal) | Tutup pratinjau | test_webapp_buttons |
| `btn-template-save` (submit) | Berfungsi (API) | `POST /api/templates` atau `/api/templates/update` | test_webapp_templates |
| `btn-tpl-cancel-edit` | Berfungsi (lokal); tersembunyi di luar mode ubah | Batal ubah template | test_webapp_buttons |
| `btn-tpl-from-schedule` | Berfungsi (API); tanpa sumber → catatan tampil | `POST /api/templates/from-existing` | test_webapp_templates |
| `btn-tpl-from-worker` | Berfungsi (API); tanpa sumber → catatan tampil | `POST /api/templates/from-existing` | test_webapp_templates |
| `btn-tpl-export` | Berfungsi (API+lokal) | `GET /api/templates/export` → unduh JSON | test_webapp_templates |
| `btn-tpl-import` | Berfungsi (API) | Pemilih berkas JSON ≤64 KB → `POST /api/templates/import`, penolakan tampil | test_webapp_templates |

### Mode Flow (3) dan Jadwal (2)

| Tombol | Status | Handler → aksi | Bukti |
|---|---|---|---|
| `data-flow-mode=lokal` | Berfungsi (API) | `POST /api/flow/mode` mode lokal | test_webapp_flow |
| `data-flow-mode=flow` | **Nonaktif-jujur premium**: pilihan tersimpan, VPS Mode Flow belum terhubung (`BELUM TERHUBUNG`/`NOT VERIFIED`), premium tidak diklaim aktif, degradasi lokal dinyatakan | `POST /api/flow/mode` + status `GET /api/flow` | test_webapp_buttons/flow |
| `btn-flow-refresh` | Berfungsi (API) | Probe ulang `GET /api/flow` | test_webapp_flow |
| `btn-schedule-save` (submit) | Berfungsi (API) | `POST /api/schedules` atau `/api/schedules/update` (target orchestrator/worker/agent proyek) | test_webapp_schedules |
| `btn-schedule-cancel-edit` | Berfungsi (lokal); tersembunyi di luar mode ubah | Batal ubah jadwal | test_webapp_buttons |

Elemen klik non-tombol: 2 `<summary>` (detail arsitektur plugin, tentang
mode & model) membuka/menutup `<details>` bawaan browser — berfungsi lokal.

## Tombol dinamis (38 situs pembuatan, semua `type=button` + handler)

| Kelompok | Tombol | Status | Handler → aksi |
|---|---|---|---|
| Riwayat chat | pilih percakapan, Hapus | Berfungsi (lokal) | Muat/hapus percakapan localStorage |
| Saran awal | 3 kartu saran | **Mengisi form** | Mengisi composer + fokus, tidak mengirim |
| Pesan lama | Muat pesan lebih lama | Berfungsi (lokal) | Paging render 30 pesan |
| Aksi jawaban | Salin, Suka, Tidak suka, Bagikan, Unduh, Lainnya + 3 item menu | Berfungsi (lokal) | Clipboard, feedback localStorage, `navigator.share`/fallback salin, unduh `.txt` |
| Skill | judul skill (linklike) | Berfungsi (API) | `GET /api/skills/detail` |
| Worker | nama worker, Ganti nama, Arsipkan/Pulihkan, Hapus | Berfungsi (API) | `GET /api/workers/detail`, `POST /api/workers/rename|archive|delete` |
| Sub-chat worker | Kembali ke Orchestrator | Berfungsi (lokal) | Tampil chat orchestrator |
| Handoff | Minta QC | Berfungsi (API); **disabled+alasan tampil** bila tidak ada worker QC terpisah | `POST /api/handoffs/qc` |
| Jadwal | Jalankan sekarang, Jeda/Lanjutkan, Ubah, Hapus | Berfungsi (API) | `POST /api/schedules/run-now|update|delete`; Ubah mengisi form |
| Template | Pakai | **Mengisi form** | Mengisi composer/form jadwal/worker, tidak menjalankan |
| Template | Pratinjau, Duplikat, Ubah, Hapus (Ubah/Hapus hanya template pengguna) | Berfungsi (lokal/API) | Pratinjau lokal; `POST /api/templates/duplicate|delete`; Ubah mengisi form |
| Proyek | Buka, Ubah, Hapus | Berfungsi (API) | `GET /api/projects/detail`, `POST /api/projects/delete`; Ubah mengisi form |
| Sumber proyek | Hapus sumber | Berfungsi (API) | `POST /api/projects/sources/delete` |
| Chat proyek | judul chat | Berfungsi (API) | `GET /api/projects/chat` |
| Agent proyek | Tugaskan, Nonaktifkan/Aktifkan, Duplikat, Simpan template, Hapus | Berfungsi (API); agent nonaktif → penugasan ditolak jujur `DITOLAK_NONAKTIF` | `POST /api/projects/agents/assign|update|duplicate|save-template|delete` |
| Mention | chip `@nama ×`, item pemilih mention | Berfungsi (lokal+API katalog) | Hapus/pilih mention; katalog `GET /api/mentions` |
| Saklar (checkbox) | koneksi Plugin MCP, skill | Berfungsi (API); status koneksi MCP **nonaktif-jujur** `NOT VERIFIED` tanpa endpoint VPS | `POST /api/plugins/toggle`, `POST /api/skills/toggle` |

## Ringkasan

- Statis: 77 tombol — 66 berfungsi penuh, 3 disabled-bersyarat beralasan
  tampil (`btn-assign`, `btn-send`, `btn-project-send`), 5 pilihan
  nonaktif-jujur eksekusi (`data-plus=think`, 2 level reasoning,
  `btn-policy-remote`, `data-flow-mode=flow`), 3 lampiran kamera/foto/file
  berfungsi lokal terbatas dengan label belum dianalisis.
- Dinamis: 38 situs tombol + 2 saklar — semua berhandler; 2 kelompok
  mengisi form saja (saran awal, Pakai template), 1 disabled-bersyarat
  beralasan tampil (Minta QC).
- Tidak ada tombol voice/mikrofon. Kotak model reasoning tetap di dalam
  composer. Panel kanan opsional berfungsi (tugas/sumber/status).
- Endpoint yang dipanggil JS seluruhnya ada sebagai route di `server.py`
  (dijaga tes `test_endpoint_js_semua_ada_di_server`).

## Tambahan: model besar tanpa API (23 Des 2026)

| Tombol | Status | Bukti |
|---|---|---|
| data-big-provider chatgpt/claude/gemini | Berfungsi: memilih penyedia, status jujur dari server | tests/test_big_model_manual.py |
| Salin paket teredaksi | Berfungsi: POST /api/big-model/manual/packet (+project_id opsional → task_id/context_version/daftar sumber ID+halaman), clipboard gagal → kotak teks salin manual | tes paket teredaksi + paket konteks proyek |
| Konteks proyek paket (big-project-select) | Berfungsi: pilihan proyek dari GET /api/projects; tanpa konteks = label sitasi tidak dapat diverifikasi | tes UI + paket konteks |
| Buka penyedia tab baru | Berfungsi: URL resmi dari backend saja (chatgpt.com/claude.ai/gemini.google.com), login+kirim manual user | tes URL resmi |
| Impor jawaban | Berfungsi: POST /api/big-model/manual/import, sitasi penyedia+model dinyatakan user+waktu, validasi sitasi [src-…, halaman N] ke indeks proyek yang sama (terverifikasi hanya ID+halaman cocok, selain itu tidak terverifikasi + alasan), audit hash-chain | tes impor+sitasi + 5 kasus fixture tes |
| Status penyedia | Jujur: siap login manual → menunggu jawaban → impor manual terbukti hanya sesudah impor nyata; belum ada impor nyata = belum terhubung | tes transisi status |
