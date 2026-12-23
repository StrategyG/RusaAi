# Aplikasi Web Lokal — RusaAi (lokal) + Verity MCP & Zero-Cost Studio MCP (VPS)

Versi aplikasi **1.7.0**. Biaya **Rp0**, server HTTP stdlib Python saja
(tanpa dependency baru), UI bind bawaan **hanya 127.0.0.1** (LAN opt-in ber-token, lihat di bawah), tanpa aset
eksternal/CDN.

## Arsitektur deployment (keputusan pemilik, 23 Des 2026)

- **RusaAi berjalan lokal** di PC pengguna (routing T0–T4, policy,
  diagnosis instalasi).
- **MCP terpisah dari RusaAi.** Verity MCP dan Zero-Cost Studio MCP
  adalah layanan/repo terpisah yang **berjalan remote di VPS**; kode
  MCP tidak disalin ke repo RusaAi sebagai deployment final.
- **UI RusaAi hanya klien MCP**: panel "Plugin MCP (layanan terpisah
  di VPS)" adalah daftar koneksi MCP eksternal (endpoint+token dari
  environment variable, status probe, saklar aktif/nonaktif), bukan
  server MCP tertanam di RusaAi.
- RusaAi tetap jalan lokal walau MCP mati/tidak terkonfigurasi
  (degradasi `partial_or_blocked` untuk fitur yang butuh MCP).

Ini menggantikan asumsi all-local sebagai deployment final. Komponen
in-process yang masih ada di bundle (`verity_mcp/`, `zero_cost_studio/`)
tetap berfungsi sebagai **fallback uji offline** dan di UI/API selalu
dilabeli sumber **“lokal (uji)”** — bukan eksekusi MCP remote final.
Fitur routing RusaAi dilabeli “lokal”; manifest/biaya/eval/policy
in-process dilabeli “lokal (uji)”; probe dan `tools/call` ke VPS
dilabeli “remote VPS”.

**Status saat ini: endpoint dan autentikasi/tunnel MCP VPS belum
ditetapkan, dan VPS belum terverifikasi hidup.** Tanpa konfigurasi
endpoint, status kedua MCP remote di dashboard jujur **NOT VERIFIED /
belum terkonfigurasi** — aplikasi tidak mengarang URL bawaan. Uji G6
mode remote (RusaAi lokal ↔ MCP VPS) juga **belum ada**; G6 yang ada
menguji mode all-local di mesin target.

## Konfigurasi endpoint MCP remote (environment variable)

Token hanya dari environment variable di mesin lokal; jangan tulis
token ke kode, file konfigurasi yang di-commit, atau zip. Contoh nama
variabel tanpa nilai rahasia ada di `webapp/contoh-env.txt`.

| Variabel | Isi |
|---|---|
| `RUSAAI_VERITY_MCP_URL` | URL endpoint Verity MCP di VPS (https) |
| `RUSAAI_VERITY_MCP_TOKEN` | Token Bearer Verity MCP (bila server mewajibkan) |
| `RUSAAI_STUDIO_MCP_URL` | URL endpoint Zero-Cost Studio MCP di VPS (https) |
| `RUSAAI_STUDIO_MCP_TOKEN` | Token Bearer Zero-Cost Studio MCP (bila diwajibkan) |
| `RUSAAI_MCP_TIMEOUT_SEC` | Opsional, timeout probe/call 1–30 dtk (default 5) |

Keamanan URL: host non-loopback **wajib https**; http hanya diterima
untuk loopback (uji lokal). URL berkredensial (`user:pass@`), skema
lain, dan fragment ditolak. Redirect tidak diikuti. Token dikirim
sebagai header `Authorization: Bearer …` dan tidak pernah ditampilkan
di UI/log; query string URL juga tidak ditampilkan.

Probe health remote melakukan JSON-RPC `initialize` lalu `tools/list`
(transport streamable HTTP; respons JSON maupun SSE diterima) dan
menampilkan status terhubung/gagal + jumlah/nama tool yang benar-benar
diterima. Tombol “Evaluasi policy — remote VPS” memanggil
`tools/call policy_evaluate` ke Zero-Cost Studio MCP remote; tanpa
konfigurasi hasilnya NOT VERIFIED.

### Windows — PowerShell (sesi ini saja)

```powershell
$env:RUSAAI_VERITY_MCP_URL = "https://<host-vps>/<path-mcp-verity>"
$env:RUSAAI_VERITY_MCP_TOKEN = "<token-dari-pengelola-vps>"
$env:RUSAAI_STUDIO_MCP_URL = "https://<host-vps>/<path-mcp-studio>"
$env:RUSAAI_STUDIO_MCP_TOKEN = "<token-dari-pengelola-vps>"
python -m webapp
```

### Windows — cmd (sesi ini saja)

```bat
set RUSAAI_VERITY_MCP_URL=https://<host-vps>/<path-mcp-verity>
set RUSAAI_VERITY_MCP_TOKEN=<token-dari-pengelola-vps>
set RUSAAI_STUDIO_MCP_URL=https://<host-vps>/<path-mcp-studio>
set RUSAAI_STUDIO_MCP_TOKEN=<token-dari-pengelola-vps>
python -m webapp
```

### Linux/macOS

```sh
export RUSAAI_VERITY_MCP_URL="https://<host-vps>/<path-mcp-verity>"
export RUSAAI_VERITY_MCP_TOKEN="<token-dari-pengelola-vps>"
export RUSAAI_STUDIO_MCP_URL="https://<host-vps>/<path-mcp-studio>"
export RUSAAI_STUDIO_MCP_TOKEN="<token-dari-pengelola-vps>"
python3 -m webapp
```

Placeholder `<host-vps>`/`<path-…>`/`<token-…>` di atas bukan alamat
nyata — isi hanya setelah endpoint dan autentikasi VPS ditetapkan.

## Cara menjalankan

Syarat: Python 3.10+ (SDK `mcp` opsional — tanpa itu dashboard tetap
jalan; statusnya ditampilkan jujur di kartu Verity lokal (uji)).

- **Windows:** klik dua kali `JALANKAN-APLIKASI.bat` (set env dulu di
  terminal yang sama bila memakai mode remote, lalu jalankan
  `python -m webapp` dari terminal itu)
- **Linux/macOS:** `./jalankan-aplikasi.sh`
- **Manual:** `python -m webapp` (dari folder bundle/paket ini)

Lalu buka <http://127.0.0.1:8765/> (browser dibuka otomatis; matikan
dengan `--no-browser`). Port lain: `python -m webapp --port 9000` atau
env `WEBAPP_PORT`. Berhenti: Ctrl+C di terminal.

**HP di Wi-Fi yang sama (opt-in):** `python -m webapp --lan` mencetak
URL `http://<IP-LAN-PC>:8765/?token=...`; buka sekali di browser HP
(token menjadi cookie HttpOnly, URL dibersihkan). Tanpa token benar
semua endpoint 401. Token acak tiap server dimulai kecuali env
`WEBAPP_LAN_TOKEN` ditetapkan. Hanya Wi-Fi tepercaya — trafik LAN
HTTP, bukan HTTPS. Detail: `docs/UJI-PC-HP.md`.

## Fitur (semua dari kode nyata, bukan dummy)

- **Status deployment** — RusaAi lokal; Verity MCP remote VPS dan
  Zero-Cost Studio MCP remote VPS (terkonfigurasi/tidak, hasil probe
  initialize + tools/list); fallback lokal (uji) terlabel terpisah.
- **Uji routing RusaAi (lokal)** — input tugas (+ tool opsional) →
  keputusan `route_task` nyata (tier T0–T4, alasan, rule, biaya Rp0).
- **Evaluasi policy** — jalur lokal (uji) in-process dan jalur remote
  VPS (`tools/call policy_evaluate`) terlabel jelas. Tidak ada aksi
  eksternal/publish yang dijalankan.
- **Manifest, biaya, eval 120 (lokal (uji))** — dari kode Zero-Cost
  Studio in-process bundle.
- **Versi** — dari file `VERSION`, `VERITY-PIN.md`, dan modul komponen.

## Keamanan

Bind loopback bawaan; LAN hanya opt-in `--lan` wajib token akses (host lain ditolak), batas body 16 KB, input teks
dibatasi, output diredaksi (`rusa_ai/redact.py`) dan path absolut
disamarkan, kredensial/env tidak ditampilkan, tidak ada endpoint shell
bebas, header CSP `default-src 'self'`. Panggilan jaringan keluar
hanya probe/call ke endpoint MCP remote yang dikonfigurasi operator.

## Batasan yang jujur

- **Endpoint/autentikasi/tunnel MCP VPS belum ditetapkan; VPS belum
  terverifikasi hidup.** Status remote NOT VERIFIED sampai endpoint
  dikonfigurasi dan probe dari mesin pengguna berhasil. Tes otomatis
  mode remote memakai fixture server MCP di loopback — itu bukti
  klien bekerja, **bukan** bukti VPS hidup.
- **Verity BI penuh tidak ter-embed.** Verity BI ter-pin tertulis di
  `VERITY-PIN.md` (commit `4781827`) dan tidak disalin ke bundle;
  fallback lokal (uji) adalah server verifikasi `verity_mcp/`
  (7 tool read-only tersandbox).
- Di bundle pengembangan, verifikasi manifest dapat menunjukkan
  `entry:mismatch` untuk file yang berubah dan belum ter-commit — itu
  laporan apa adanya. Paket zip mandiri membawa `MANIFEST.sha256`
  yang dibuat untuk isi paketnya.
- Status di PC target (i5 gen 6, RAM 8 GB, tanpa GPU) **NOT VERIFIED**
  sampai dijalankan di mesin itu, termasuk uji G6 mode remote yang
  belum ada.
- Vonis bundle tetap **FAIL jual umum / HOLD pilot berbayar**. Aplikasi
  ini untuk pemakaian lokal/pilot terkontrol — bukan klaim
  production-ready atau layak jual.


## Fitur v1.2.0 — Chat, Plugin MCP, Skill

UI punya empat tab: **Chat**, **Dashboard** (fitur v1.1 tetap ada),
**Plugin MCP (layanan terpisah di VPS)**, dan **Skill**.

### Chat
Pola chat umum: sidebar riwayat percakapan (buat baru/pilih/hapus),
area pesan, kotak input (Enter kirim, Shift+Enter baris baru), pilihan
mode Otomatis/Routing saja/Policy saja, dan indikator status RusaAi
lokal + kedua MCP remote + model lokal.

Backend `POST /api/chat` memproses pesan dengan `route_task` RusaAi
nyata (tier T0–T4, ALLOW/DENY/PERLU PERSETUJUAN, alasan, rule) dan
`policy_evaluate` Zero-Cost Studio lokal (uji) bila tool terdeteksi.
Jawaban disusun deterministik dari hasil nyata itu dan dilabeli
"jawaban deterministik RusaAi, bukan model bahasa". Chat tidak
mengeksekusi tool sendiri.

**Model lokal: NOT VERIFIED / belum terhubung** selama file model GGUF
dan runtime `llama_cpp` belum tersedia dan teruji di mesin pengguna;
statusnya ditampilkan jujur di UI (`GET /api/model`). UI tidak
pura-pura memakai model bahasa.

Riwayat chat tersimpan **hanya di localStorage browser pengguna**,
tidak dikirim keluar dan tidak disimpan server.

### Plugin MCP (layanan terpisah di VPS)
Daftar koneksi MCP eksternal: Verity MCP dan Zero-Cost Studio MCP
remote VPS (status probe nyata mekanisme v1.1; NOT VERIFIED bila
endpoint belum dikonfigurasi), plus modul lokal `studio_bridge` bila
ada di bundle (dilabeli bukan MCP/deployment final). Saklar
aktif/nonaktif per plugin benar-benar berpengaruh: plugin nonaktif
tidak di-probe dan tidak dipanggil (termasuk `policy-remote` ditolak
409 NONAKTIF). Pilihan tersimpan lokal di file state mesin pengguna
(env `WEBAPP_STATE_FILE`, default `~/.rusaai-webapp/state.json`).

### Skill lokal
Daftar skill nyata dibaca dari folder skill mesin pengguna
(`~/workspace/custom-skills`, `/opt/muse/skills`, `skills/` di bundle;
dapat ditimpa env `WEBAPP_SKILL_DIRS`), nama+deskripsi dari `SKILL.md`,
dengan pencarian/filter. Klik skill menampilkan ringkasan isi
`SKILL.md` (dipotong 4.000 karakter, teredaksi). Saklar aktif/nonaktif
tersimpan lokal di file state yang sama. **Saklar skill di UI ini
adalah preferensi lokal RusaAi dan belum tentu mengubah perilaku
Muse/agent lain.**

### Reasoning model besar (finishing)
RusaAi memiliki jalur reasoning ke model AI besar lewat
`rusa_ai/hybrid.py` (`HybridOrchestrator` + `BigModelHTTP`
OpenAI-compatible). Di UI chat ada pilihan jalur **"Lokal saja"** vs
**"Reasoning model besar (finishing)"** dan indikator status model
besar. Konfigurasi hanya lewat environment variable, tanpa API
key/billing baru dibuat aplikasi:

| Variabel | Isi |
|---|---|
| `RUSA_BIG_MODEL_URL` | Endpoint https `.../v1/chat/completions` |
| `RUSA_BIG_MODEL` | Nama model besar (boleh ditampilkan di UI) |
| `RUSA_BIG_MODEL_API_KEY` | Kunci, dibaca sesaat, tidak ditampilkan/disimpan |

Model besar hanya dipanggil untuk tugas kompleks/keyakinan lokal
rendah/tier T2 sesuai logika hybrid; paket yang dikirim teredaksi dan
terbatas; model besar tidak mengeksekusi tool dan tidak mengubah
policy. Jawaban chat menampilkan jalur yang dipakai (lokal / finishing
model besar) dan ringkasan reasoning bila ada dari hasil nyata.
**Bila belum terkonfigurasi, statusnya jujur
`BLOCKED_NEEDS_BIG_MODEL`** dan chat lokal tetap jalan (degradasi),
bukan dummy mengaku reasoning. Status bisa dicek di `GET /api/big-model`
(tanpa nilai kunci).

### Model besar tanpa API (manual ChatGPT/Claude/Gemini)

Keputusan pemilik 23 Des 2026: model besar juga bisa dipakai **tanpa
API** dari kotak **Model reasoning** di composer. Alurnya manual dan
jujur — RusaAi tidak login, tidak menyimpan kredensial/cookie/token
sesi, tidak mengirim otomatis, dan tidak scraping:

1. Pilih penyedia (ChatGPT/Claude/Gemini), tulis tugas di kolom chat,
   opsional pilih **Konteks proyek paket**, klik **Salin paket
   teredaksi** (`POST /api/big-model/manual/packet` dengan
   `project_id` opsional; paket dari `HybridOrchestrator.build_packet`,
   ter-redaksi). Paket selalu membawa `task_id`; bila `project_id`
   diberikan, paket konteks memuat `context_version` proyek + daftar
   sumber (`source_id` + halaman tersedia) dan instruksi format sitasi
   kanonis `[src-..., halaman N]`. Proyek asing ditolak, bukan
   diam-diam tanpa konteks.
2. Klik **Buka penyedia di tab baru** (hanya situs resmi
   chatgpt.com/claude.ai/gemini.google.com), login dan kirim paket
   sendiri di browser Anda.
3. Klik **Impor jawaban**, tempel jawaban + nama model yang tampil di
   penyedia (`POST /api/big-model/manual/import`, `project_id`/
   `task_id` opsional; konteks efektif adalah proyek paket menunggu).
   Impor tersimpan di state lokal bersitasi penyedia + model + waktu
   dan tercatat di audit log; jawaban tampil di chat dengan sitasinya
   **dan label validasi sitasi sumber**.

Validasi sitasi impor: sitasi `source_id`+halaman pada jawaban
diparsing lalu dicocokkan ke indeks proyek yang sama. **Terverifikasi
hanya bila ID sumber ada di proyek itu dan halamannya termasuk
halaman tersedia** (keseluruhan hanya bila semua sitasi cocok);
selain itu **tidak terverifikasi** dengan alasan `halaman_salah` /
`id_tidak_ada` / `proyek_lain` / `tanpa_sitasi` (atau konteks/task
tidak cocok) — tidak pernah dilabeli terverifikasi di luar syarat
itu. Tanpa konteks proyek, sitasi tidak dapat diverifikasi.

Status per penyedia (`GET /api/big-model/manual`) berasal dari catatan
lokal nyata: **siap login manual** → **menunggu jawaban** (sesudah
paket dibuat) → **impor manual terbukti** (hanya sesudah impor nyata
tercatat; itu bukti impor, **bukan** bukti sitasi benar — validasi
sitasi dilaporkan terpisah). Jalur env/API di atas tetap terpisah dan
tetap `BLOCKED_NEEDS_BIG_MODEL` bila belum dikonfigurasi.

## Pembaruan v1.2.1 — UI bersih premium + performa ringan

Desain ulang tampilan tanpa mengubah fitur/label kejujuran v1.2.0:
tema terang netral, satu warna aksen teal, garis tipis, bayangan
sangat halus, tanpa gradasi/dekorasi ramai, tipografi sistem, ikon
SVG inline (tanpa emoji-ikon), status berupa titik berwarna + teks
singkat, chip tier/verdict ringkas. Sidebar percakapan ramping dan
bisa dilipat di desktop; di layar kecil menjadi overlay dengan
scrim. Composer chat ringkas (pilihan mode/jalur + tombol Kirim
dalam satu baris, catatan model di dalam lipatan "Tentang mode &
model"), area bawah aman dari safe-zone HP
(`env(safe-area-inset-bottom)`). Keadaan kosong (belum ada chat,
plugin/skill kosong/tidak cocok) tampil rapi dan jujur, lengkap
dengan saran tugas awal yang hanya mengisi kotak input.
Aksesibilitas dasar: fokus terlihat (`:focus-visible`), kontras teks
cukup, target sentuh >=40 px, `aria-label`/`aria-expanded` pada
tombol ikon, transisi ringan dan dimatikan pada
`prefers-reduced-motion`.

Performa terukur (VM pengembangan, bukan PC target):

- Ukuran statis: `index.html` 12.525 B + `app.css` 11.471 B +
  `app.js` 24.149 B = **48.145 B total** (v1.2.0: 37.662 B; target
  <150 KB). Terkompresi gzip dari server: HTML 3.650 B, CSS
  3.140 B, JS 6.775 B.
- Server mendukung **gzip stdlib** (respons >=512 B bila klien
  mengirim `Accept-Encoding: gzip`), cache statis di memori dengan
  **ETag + 304** dan `Cache-Control: private, max-age=3600` untuk
  CSS/JS (HTML `no-cache`, API tetap `no-store`).
- Waktu respons lokal median 15x sesudah warmup: `GET /` 1,93 ms,
  `GET /` gzip 1,80 ms, `GET /static/app.js` gzip 2,84 ms,
  `POST /api/chat` 21,84 ms, `GET /api/health` 75,07 ms. Rentang
  menunjukkan spike sesekali di VM bersama; angka PC i5 target
  **NOT VERIFIED**.
- Render efisien: riwayat chat menampilkan 30 pesan terakhir
  (tombol "Muat pesan lebih lama" untuk sisanya), pesan baru
  ditambahkan ke DOM tanpa render ulang seluruh daftar, daftar
  riwayat/plugin/skill dibangun dengan `DocumentFragment`,
  pencarian skill di-debounce 180 ms dengan pembuangan hasil lama
  dan render dibatasi 60 kartu pertama (jumlah total tetap
  ditampilkan jujur).

Batasan yang tetap: model besar belum terhubung
(`BLOCKED_NEEDS_BIG_MODEL` tanpa konfigurasi), endpoint MCP VPS
NOT VERIFIED, tampilan/performa di PC i5 dan HP pengguna belum
teruji visual/nyata.

## Pembaruan v1.3.0 — Chat orchestrator + worker sub-chat, UI smooth & fluid

Arah arsitektur pemilik (23 Des 2026): **RusaAi lebih ke arah chat
orchestrator, sub-chat menjadi worker.**

- **Chat utama = Orchestrator** (sidebar atas): menerima perintah,
  memecah tugas, menugaskan ke worker, mengumpulkan handoff, lalu
  melaporkan ke pengguna. Riwayat orchestrator tetap di localStorage
  browser.
- **Sub-chat = Worker** (sidebar bawah): tiap worker punya nama,
  peran, charter singkat, status (siap/berjalan/menunggu/selesai/
  terblokir/arsip), tugas aktif, percakapan sendiri, dan
  handoff berbukti. Worker bawaan adalah set minimal jujur
  **Produksi, QC, Marketing** (struktur 8 worker lama tidak terbukti
  di disk bundle) dan bisa diubah: pengguna dapat membuat worker
  baru (nama/peran/charter), mengarsipkan, memulihkan, dan menghapus
  worker dari UI.
- **Penugasan dari UI**: panel "Tugaskan" (pilih worker + tugas) atau
  pola perintah di chat orchestrator `tugaskan Produksi: <tugas>`.
  Tugas masuk ke percakapan worker itu, status worker berubah, worker
  memproses dengan kemampuan nyata yang ada (routing/policy
  deterministik RusaAi; jalur finishing model besar bila dipilih dan
  terkonfigurasi), lalu mengembalikan **handoff** ke orchestrator
  berisi hasil + bukti (tier, verdict, rule, policy, jalur, versi
  aplikasi) + pemilik.
- **Aturan ditegakkan di kode server** (`webapp/workers.py`), bukan
  hanya UI: **WIP maksimal 3 tugas aktif** — penugasan ke-4 saat 3
  aktif diantrekan dengan pesan jelas dan naik otomatis saat slot
  bebas; **produsen tidak meloloskan hasil sendiri** — handoff tugas
  produksi berstatus `menunggu_qc` sampai worker QC terpisah memberi
  vonis lolos/revisi berdasarkan kriteria eksplisit deterministik
  (bukti ada, versi tercatat, pemilik bukan penilai, tier/verdict
  tercatat, verdict bukan DITOLAK, policy bukan DENY, hasil tidak
  kosong); **handoff wajib bukti/versi/pemilik** — tanpa itu tidak
  bisa ditandai selesai.
- **State lokal saja**: worker, tugas, handoff, dan percakapan worker
  tersimpan di file state lokal webapp yang sama (env
  `WEBAPP_STATE_FILE`, default `~/.rusaai-webapp/state.json`),
  riwayat per worker terpisah (maks 200 pesan/worker, render
  30 pesan terakhir), sidebar responsif bisa dilipat seperti v1.2.1.
- **Kejujuran worker**: worker adalah sub-chat lokal RusaAi dengan
  state lokal. Selama model/agent eksternal belum terhubung, hasil
  worker adalah pemrosesan deterministik lokal dan dilabeli begitu —
  bukan klaim agent otonom eksternal yang berjalan.

Contoh alur: di chat orchestrator ketik
`tugaskan Produksi: cek health komponen` → tugas berjalan di worker
Produksi → handoff `menunggu_qc` berbukti tier T0/DIIZINKAN → buka
worker Produksi, klik **Minta QC** (penilai worker QC) → vonis LOLOS
→ tugas selesai dan ringkasannya tercatat di chat orchestrator.

### Smooth & fluid tanpa mengorbankan performa

Transisi 150–220 ms hanya `transform` + `opacity` (GPU-friendly)
dengan easing halus; fade-slide saat pindah orchestrator/worker dan
pesan/kartu baru masuk; hover/aktif lembut; sidebar lipat beranimasi
transform; scroll halus; indikator status berdenyut halus (opacity).
Tidak ada animasi layout (width/height/top), blur besar, bayangan
berat beranimasi, atau library animasi. `prefers-reduced-motion`
mematikan seluruh transisi/animasi dan scroll halus. Tes statis
memastikan tidak ada transisi properti layout di CSS.

Angka performa v1.3.0 dicatat di laporan rilis paket ini (ukuran
statis per file + total dan median waktu respons dari ekstrak
bersih); anggaran statis tetap <150 KB. Batasan yang tetap: worker
lokal deterministik, model besar/MCP VPS belum terhubung
(NOT VERIFIED), tampilan/performa di PC i5 dan HP pengguna belum
teruji visual/nyata.

### Tampilan gelap premium (referensi pola pengguna)

Tema gelap menjadi tampilan utama: latar hitam, permukaan abu
gelap, teks putih, radius besar, garis sangat tipis. Tombol pil
melayang di atas (menu, pil mode Lokal/Reasoning dengan label
BLOCKED bila model besar belum terkonfigurasi, suara hanya aktif
bila browser mendukung dikte — selain itu nonaktif berlabel belum
terhubung), sapaan "Hai, Tuan Muda — Kita mulai dari mana?" dengan
kartu saran yang hanya mengisi composer, composer pil besar
(tombol + kiri, placeholder "Tanya RusaAi", mikrofon/kirim kanan),
menu + melayang (Kamera/Foto/File = lampiran lokal yang hanya
namanya dicatat dan dinyatakan belum dianalisis model; Plugin MCP =
panel layanan terpisah di VPS; Berpikir lebih keras = jalur
reasoning model besar berlabel BLOCKED_NEEDS_BIG_MODEL bila belum
terkonfigurasi), navigasi bawah empat ikon
(Orchestrator/Worker/Pustaka/Menu), halaman Menu grid kartu besar
(Pustaka, Proyek dan Terjadwal berlabel belum terhubung, Worker,
Plugin MCP, Skill/Sesuaikan, Dashboard), tabel jawaban garis tipis
bila jawaban berisi tabel markdown, dan ikon aksi jawaban kecil
(salin berfungsi nyata; suka/tidak suka tersimpan lokal; bagikan
memakai Web Share atau salin). Pola tampilan diadopsi dari
referensi pengguna tanpa menyalin merek/logo pihak lain.

## Pembaruan v1.3.1 — Kotak pemilih reasoning di kolom chat

**Kotak pemilih tingkat reasoning** berada **di dalam kolom
chat/composer** (susunan: tombol +, kolom teks, kotak reasoning,
tombol Kirim) dan menampilkan pilihan aktif. Tidak ada voice
chat/mikrofon sama sekali di UI.
Ketuk kotak untuk memilih:

| Tingkat | Arti nyata |
|---|---|
| Lokal saja | Routing + policy deterministik lokal, Rp0, model besar tidak dipanggil |
| Reasoning standar | Finishing model besar, anggaran maks **1.024 token** |
| Reasoning lebih besar | Finishing model besar, anggaran maks **4.096 token** |

Tingkat dipetakan nyata ke anggaran `max_tokens` panggilan model
besar (`rusa_ai/hybrid.py`); bukan sekadar label. Nama model hanya
ditampilkan bila terkonfigurasi lewat env `RUSA_BIG_MODEL`; bila
belum, kotak dan menu berlabel jujur **belum terhubung /
BLOCKED_NEEDS_BIG_MODEL** dan chat lokal tetap jalan. Pilihan
tersimpan lokal di localStorage browser, menjadi satu sumber
kebenaran yang tersinkron dengan menu "Berpikir lebih keras" (memilih tingkat lebih besar), serta
berlaku untuk chat orchestrator dan pemrosesan worker berikutnya.
Jawaban tetap dilabeli jalur yang dipakai + tingkat reasoning.
Tidak ada kontrol suara/dikte di mana pun.

## Pembaruan v1.4.0 — Task engine terpisah + token visual referensi

Masukan pendapat kedua (kritik, bukan keputusan) yang diadopsi:
**task engine backend lokal terpisah dari chat** adalah sumber
kebenaran status tugas; chat orchestrator/worker hanya tampilan.
Tiap tugas punya task ID, parent/dependency, owner, versi tugas,
timeout, retry (jumlah+batas), dan kunci idempotensi (penugasan
ganda dengan kunci sama mengembalikan tugas lama, tidak
menggandakan). State machine eksplisit
`queued -> running -> review -> completed` plus `blocked/failed/
canceled`; tiap transisi menyimpan alasan+waktu (field
`transitions` di API), transisi tidak sah ditolak server.
Tugas `running` yang ditemukan sesudah restart dipulihkan ke
`blocked` beralasan, bukan dianggap selesai. Browser tidak pernah
langsung ke MCP VPS; backend lokal tetap gerbang koneksi MCP
(token env, timeout). Endpoint baru: `GET /api/tasks`,
`POST /api/tasks/retry|cancel|transition`, penugasan menerima
`parent_id/depends_on/timeout_sec/max_retries/idempotency_key`,
detail worker menerima `limit/offset` untuk paging riwayat.

Aturan: WIP worker maks 3 aktif **terpisah** dari inferensi lokal
maks **1 bersamaan** — tugas yang kalah antre inferensi kembali
`queued` dengan alasan transparan. QC ditegakkan backend: produsen
tidak bisa meloloskan sendiri, dan **tanpa reviewer QC independen
tugas `blocked`** (menunggu reviewer), bukan `completed`. Kartu
worker menampilkan tugas aktif, alasan status, siapa/apa yang
ditunggu, bukti terakhir, dan tindakan berikutnya.

Kotak model reasoning tetap di dalam kolom chat, terpisah dari
tombol +, tanpa voice chat/mikrofon. Label konsekuensi jujur:
Lokal saja = data tetap lokal; Reasoning standar/lebih besar =
paket teredaksi dikirim ke finishing model besar, tanpa akses
tool, maks 1.024/4.096 token, belum terhubung =
BLOCKED_NEEDS_BIG_MODEL.

Token visual pola referensi pengguna (bukan merek/logo): latar
hitam pekat, permukaan #2b2b2b-#333, garis sangat tipis, radius
besar/pil penuh, tanpa shadow/blur, aksen biru lembut seperlunya,
sans sistem (sapaan 21px dua baris, jawaban 16,5px/1,55, label
menu 16px semibold), menu + lembar melayang ikon lingkaran, kartu
saran, grid menu 2 kolom, navigasi bawah hanya layar kecil,
sidebar padat di desktop, tabel garis horizontal tipis, aksi
jawaban ikon kecil, target sentuh >=44px, transisi 150-220 ms
transform+opacity, prefers-reduced-motion dihormati.

Uji penerimaan terukur (VM bersama, ekstrak bersih; PC i5 target
NOT VERIFIED): statis mentah **106.647 B** (HTML 24.120 + CSS
24.082 + JS 58.445) dari anggaran <150 KB, gzip **27.055 B**;
cold start proses sampai UI+aset siap **0,48-1,37 dtk** (batas
2,5 dtk); POST /api/chat sesudah warmup median **7,30 ms**, p95
**70,35 ms** (batas 100 ms; proksi server, render browser tidak
diukur; spike VM bersama terlihat di p95); riwayat fixture 500
pesan: 50 pertama **72,32 ms** (batas 500 ms), halaman berikut
**11,35 ms** (batas 300 ms). Tes webapp **85/85 lolos**
(64 lama + 7 task engine + 7 audit tombol + 7 jadwal) termasuk dari ekstrak bersih.

## Pembaruan v1.5.0 — Audit semua tombol + Jadwal pengerjaan autonomus

Audit tombol/fitur: tidak ada tombol mati/palsu — tiap tombol
berfungsi atau nonaktif jujur beralasan (kartu Proyek). Menu
sidebar Esc/klik luar menutup, pil Orchestrator, panel Pengaturan
nyata (hapus riwayat/feedback lokal), kartu saran mengisi composer,
navigasi bawah layar kecil, menu + (Kamera/Foto/File lampiran lokal
pratinjau + hapus + batas jenis/ukuran berpesan galat; Plugin MCP
terpisah VPS; Berpikir lebih keras satu sumber kebenaran kotak
model), input Enter/Shift+Enter/auto-resize/kirim nonaktif saat
kosong/indikator memproses + tombol Berhenti (membatalkan menunggu;
panggilan yang sudah jalan di server mungkin tetap selesai, hasil
tidak ditampilkan), aksi jawaban salin/suka lokal/bagikan/unduh/
menu, worker buat/pilih/ganti nama/arsip/hapus/tugaskan, plugin
probe+saklar, skill cari debounce/detail/saklar, dashboard,
pencarian riwayat, keadaan kosong/memuat/galat, aria-label,
target sentuh >=44px, prefers-reduced-motion. Perilaku browser
nyata (klik, kamera, clipboard, share, HP) NOT VERIFIED di VM.

**Jadwal pengerjaan AUTONOMUS** (halaman Terjadwal, mesin backend
`webapp/schedules.py`, zona Asia/Jakarta): buat/ubah/jeda/
lanjutkan/hapus/jalankan sekarang, pola sekali/harian/mingguan,
tujuan worker/orchestrator, tingkat reasoning, daftar status +
waktu berikutnya + hasil terakhir, riwayat eksekusi
PASS/FAIL/BLOCKED berbukti. Saat waktunya tiba RusaAi sendiri
memulai tugas tanpa klik, memantau sampai selesai/gagal/
terblokir, melaporkan ke chat Orchestrator + riwayat. Tugas
worker masuk task engine (WIP <=3, inferensi maks 1, antre
transparan BLOCKED beralasan). Gagal: retry maks 2x backoff 30
lalu 120 detik, sesudah itu FAIL tercatat. Terlewat saat backend
mati: catch-up SEKALI slot terlewat terbaru, tercatat catch-up,
idempoten per jadwal+slot (restart tidak menggandakan). Tugas
berbau biaya/publish/komunikasi eksternal/hapus permanen berhenti
BLOCKED menunggu persetujuan user, tidak dieksekusi autonomus.
Jadwal hanya berjalan saat aplikasi/backend lokal hidup.


## Mode Flow — fitur premium RusaAi (v1.6.0)

Nama persisnya **Mode Flow** (fitur premium RusaAi, **bukan Google
Flow**). Pemilih mode **Lokal / Mode Flow** di tab Mode Flow, tersimpan
lokal. Mode Lokal: semua di PC ini. Mode Flow: RusaAi memiliki **VPS
sendiri** — Verity MCP + Zero-Cost Studio MCP + worker berat + jadwal
autonomus berjalan di VPS Mode Flow, RusaAi lokal tetap
orchestrator/klien lewat gateway backend lokal (token dari env tidak
pernah ke browser). Panel Mode Flow: status VPS (hidup/mati/belum
terhubung), endpoint tanpa token, health kedua MCP (probe nyata bila
endpoint terkonfigurasi env `RUSAAI_VERITY_MCP_URL/_TOKEN` +
`RUSAAI_STUDIO_MCP_URL/_TOKEN`), beban worker, jadwal VPS, saklar
pindah mode. **VPS Mode Flow nyata belum terverifikasi hidup**: tanpa
endpoint status NOT VERIFIED/belum terhubung, memilih Mode Flow saat
VPS mati = degradasi `partial_or_blocked`, premium tidak diklaim
aktif, pekerjaan lokal tetap jalan. Aplikasi tidak membeli VPS/biaya.

## Template (v1.6.0)

Pustaka template lokal berkategori Tugas, Worker, Jadwal, Proyek,
Prompt (tab Template + kartu Pustaka), pencarian + filter kategori.
Bawaan: Roadmap harian, QC produksi, Riset pasar, Laporan mingguan,
Proyek baru (variabel `{{...}}` ditandai). Buat/ubah/duplikat/hapus
sendiri, simpan dari jadwal/worker yang ada, pratinjau sebelum pakai.
Pakai sekali klik hanya mengisi composer/form terkait — tidak
menjalankan apa pun, tidak melewati gerbang biaya/publish/
persetujuan. Impor/ekspor JSON lokal tervalidasi skema + batas 64 KB,
galat jelas, ekspor tanpa secret.

## Chat Project + Agent AI + integrasi antar chat (v1.7.0)

Tab Proyek: buat/ubah/hapus proyek (nama + instruksi), upload sumber
(.txt/.md/.csv/.json + .pdf berteks terindeks lokal dengan sitasi
halaman — ekstraksi stdlib FlateDecode/Tj/TJ, PDF pindaian/terenkripsi
jujur belum terindeks; .docx tersimpan belum terindeks; gambar .png/.jpg/.webp maks 512 KB pratinjau, belum
dianalisis model; file lain maks 1 MB; nama disanitasi; isi tidak
dieksekusi), hapus sumber, banyak chat per proyek terisolasi dari
chat umum dan antarproyek. Jawaban chat proyek dari indeks lokal
ringan dan menyebut sumber; tidak ditemukan dijawab jujur.

**Semua chat dalam proyek terintegrasi**: konteks bersama (sumber,
instruksi, keputusan, hasil, agent, tugas, jadwal). Tulis
`keputusan: ...` di chat mana pun untuk mencatat keputusan proyek;
chat lain merujuknya dengan sitasi chat asal (nama + ID + cuplikan).
Perubahan sumber/instruksi/keputusan menaikkan versi konteks proyek;
chat lama memakai konteks terkini saat dibuka/ditanya (dibaca segar
dari state proyek). Pencarian lintas chat proyek dan ringkasan proyek
deterministik lokal (keputusan, hasil terakhir, agent+status,
tugas/jadwal, sumber). Integrasi hanya di dalam proyek yang sama.

**Agent AI di dalam proyek**: tombol Buat Agent; kebutuhan bahasa
bebas atau usulan deterministik berlabel usulan (user menyetujui/
mengubah sebelum dibuat, tidak diam-diam). Agent: nama, peran,
charter, subset sumber yang boleh dipakai (isolasi ditegakkan),
skill, plugin MCP, tingkat reasoning, jadwal opsional (halaman Terjadwal, target agent proyek langsung), batas izin baca saja/tulis lokal — gerbang
biaya/publish/eksternal selalu berhenti menunggu persetujuan. Agent
tampil sebagai worker sub-chat proyek (percakapan sendiri, status
beralasan, tugas aktif), bisa diuji, diubah/duplikat/nonaktifkan/
hapus, disimpan sebagai template kategori Worker dan dibuat lagi
dari template. Orkestrasi WIP maks 3, inferensi maks 1, QC terpisah,
handoff bukti/versi/pemilik. Belum terhubung model besar/tool nyata
dinyatakan jujur (deterministik lokal / BLOCKED_NEEDS_BIG_MODEL /
plugin NOT VERIFIED).

Sumber proyek/agent tersimpan lokal di state webapp mesin pengguna.
Di Mode Flow sumber berada di VPS Mode Flow sendiri bila terhubung —
saat ini NOT VERIFIED, belum di VPS.

## Presisi UI (token tunggal)

Spasi skala 4px (4/8/12/16/20/24/32), margin layar 16px mobile/
24px desktop, radius hanya 12/16/22/999, warna hanya token (latar
#000, permukaan #2b2b2b, permukaan-2 #333, garis #3a3a3a, teks #fff,
teks-2 #c9c9c9, aksen #7db4ff; status semantik ok/bad/warn
dinyatakan), tipografi hanya 12/13.5/15/16/20/21px line-height
1.5–1.65, target sentuh >=44px, ikon garis ketebalan sama, keadaan
hover/fokus/aktif/nonaktif seragam, transisi 150–220ms
transform+opacity saja, tanpa shadow/blur/gradien, statis <150 KB.
Tes statis daftar-putih membuktikan warna/radius/font di luar token
tidak ada (pengecualian dinyatakan: scrim rgba(0,0,0,.5), lebar
layout maks, breakpoint).

## Mention @ agent/plugin/skill (v1.7.0)

Ketik `@` di composer (chat umum, worker, Chat Project) membuka
pemilih mention berpencarian berkelompok Agent AI, Plugin MCP
(layanan terpisah VPS), Skill; navigasi panah/Enter/Esc + sentuh,
status jujur tiap item. Mention menjadi chip yang bisa dihapus,
beberapa mention dalam satu pesan boleh. Saat kirim orchestrator
memanggilnya dalam batas izin: agent lewat task engine (WIP maks 3,
inferensi maks 1, handoff berbukti), plugin lewat gateway backend
bila terhubung, skill aktif tercatat diterapkan. Belum terhubung/
nonaktif dinyatakan BLOCKED beralasan di jawaban + audit panggilan
tercatat (siapa, hasil/status, waktu). Agent proyek hanya muncul/
bisa dipanggil di proyeknya.

Acuan pembangunan: SPESIFIKASI-UI-WEB-DAN-APPS-RUSAAI-2026-12-23.md.
Penyimpangan eksplisit: (1) deliverable ini webapp lokal responsif
(UI Web desktop + UI Apps layar kecil satu webapp); aplikasi Android
native BLOCKED/di luar cakupan chat ini (pekerjaan chat Android SDK
terpisah, SDK belum terverifikasi) — tidak diklaim native selesai.
(2) Panel kanan opsional web ADA (tombol toolbar, tugas/sumber/
status, pilihan tersimpan lokal; laci kanan di layar kecil).
(3) Jadwal target agent proyek langsung ADA (target_type
agent_proyek, idempoten per slot, Asia/Jakarta, gerbang persetujuan
tetap). (4) PDF berteks terindeks lokal bersitasi halaman; PDF
pindaian/terenkripsi/DOCX belum terindeks (dinyatakan jujur).
(5) Statis mentah di atas 150 KB; terkompresi gzip jauh di bawah
anggaran spesifikasi <150 KB terkompresi (angka di DEPLOY-GATE).
