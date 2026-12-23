# Gerbang Layak Deploy RusaAi — definisi + status berbukti

Definisi ini tidak dilunakkan: label tertinggi yang boleh diklaim
hanya setinggi butir yang benar-benar PASS. "Layak deploy" penuh
menuntut SEMUA butir PASS; satu BLOCKED/NOT VERIFIED berarti belum
layak deploy penuh, apa pun label pemasarannya. Status di bawah
diperbarui per commit dengan bukti angka/perintah, bukan klaim.

| # | Butir gerbang | Kriteria PASS | Status | Bukti |
|---|---|---|---|---|
| 1 | Instal bersih clone segar | Pohon segar, Python >=3.10 stdlib, tes+health jalan tanpa state lama | PASS (staging bersih lokal) | Drill salinan bersih di bawah; clone GitHub segar di mesin target NOT VERIFIED |
| 2 | CI hijau | Workflow GitHub Actions hijau di head PR + push branch basis/main | PASS | Workflow terpasang di basis 17a53a2; run CI push basis 51371569508 completed/success dan run push merge commit basis dafa7a6 (PR #137) juga success; CI head PR #136 4/4. Run push main belum ada karena main belum berubah |
| 3 | Tes penuh | `python3 -m unittest discover -s tests` 0 gagal | PASS lokal | Angka di bawah |
| 4 | Keamanan/pindai rahasia | `scripts/cek_rahasia.py` 0 temuan; bind loopback bawaan; LAN opt-in wajib token; token MCP tidak ke browser | PASS | 0 temuan; tes UI/server |
| 5 | Backup+restore drill | Backup state uji, restore, hash+isi cocok; backup rusak ditolak | PASS | Drill CLI + tes otomatis |
| 6 | Rollback tertulis+teruji sebisanya | Prosedur kode+state tertulis; rollback state teruji | PASS sebisanya | Drill restore --force; rollback kode = revert commit (belum dieksekusi di remote) |
| 7 | Health check | `/api/health` nyata menjawab + field degradasi | PASS | Skrip uji + langkah CI |
| 8 | Degradasi jujur MCP/model/VPS mati | Tanpa endpoint: NOT VERIFIED/BLOCKED_NEEDS_BIG_MODEL, chat lokal tetap jalan, tidak hijau palsu | PASS | Health drill + tes |
| 9 | Dokumentasi jalan | README instal→jalan→uji + tautan payung StrategyG | PASS | README.md, README-APLIKASI.md |
| 10 | Lisensi dinyatakan apa adanya | Lisensi final diputuskan pemilik | PASS | Apache-2.0 ter-merge ke basis (PR #135, c2fc987): LICENSE + NOTICE + metadata; cakupan hanya repo ini, Mode Flow/Verity BI terpisah tidak ikut; draf legal penjualan belum final |
| 11 | Uji PC i5/HP nyata | `scripts/uji_pc_hp.py` PASS di mesin target + audit visual | NOT VERIFIED | Ambang tertulis `docs/AMBANG-UJI-PC-HP.md`; laporan dinilai mesin oleh `scripts/nilai_laporan_uji.py` (fixture tes PASS/FAIL, bukan bukti mesin target); menunggu user menjalankan di PC/HP |
| 12 | VPS Mode Flow + endpoint MCP | Endpoint+auth terbukti probe TERHUBUNG | NOT VERIFIED | Belum ada endpoint; degradasi partial_or_blocked. Rancangan v1 disepakati (Gemini Neon 24 Des): satu operasi indeks PDF besar bersitasi dalam antrean, sandbox per pengguna, kuota halaman/menit, syarat berhenti tertulis; dibangun hanya sesudah sinyal kemauan membayar |
| 13 | Model besar reasoning | Jalur manual tanpa API terbukti satu putaran nyata user (ChatGPT/Claude/Gemini) | NOT VERIFIED | Bridge manual terbangun+teruji fixture; belum ada impor nyata; jalur env/API tetap BLOCKED_NEEDS_BIG_MODEL |
| 14 | Merge + publikasi | Perintah eksplisit pemilik | BLOCKED | PR #136 draft penggantian pohon ke main; `scripts/cek_pra_merge_main.py` menolak merge bila gerbang belum PASS (fixture tes); syarat tambahan Gemini Neon 24 Des: instal bersih, upgrade dari versi lama, rollback teruji, perbandingan perilaku lama vs baru, sitasi palsu bridge ditolak, backup-restore terverifikasi; menunggu uji PC/HP PASS + persetujuan eksplisit |

## Bukti drill (diperbarui saat commit ini dibuat)

- Soak PROXY VM 23 Des malam (`scripts/soak_proxy_vm.py --rounds 200`, laporan `docs/SOAK-PROXY-VM-2026-12-23.json`): 1.672 request chat/task/jadwal/template/project dalam 13,94 dtk, 0 error, latensi semua p50 7,0 ms p95 14,53 ms, RSS 23,99→27,73 MB; backup di tengah jalan lalu mutasi penanda, restore, server jalan lagi: hitungan state sama persis (workers 3, tasks 50, schedules 0, templates 5, projects 10) dan penanda hilang. Label jujur: proxy VM pengembang, BUKAN bukti PC i5/HP target (butir 11 tetap NOT VERIFIED).
- Tes penuh lokal: 195/195 pada basis dafa7a6 (PR #137); PR harness/checklist pra-merge menambah 10 tes fixture gerbang (205 total, dihitung ulang saat PR dibuat). Pindai rahasia 0 temuan. Matriks fitur: `docs/MATRIKS-FITUR.md`. Pembagian tugas Gemini Neon/Muse/user: `docs/PEMBAGIAN-TUGAS-GEMINI-NEON-CLAUDE-RUSAAI-2026-12-23.md`.
- Instal bersih: salinan pohon tanpa state/`__pycache__` di folder
  sementara, tes + `uji_pc_hp.py --cepat` dijalankan dari sana.
- Backup/restore: `scripts/backup_state.py` atas state uji lokal;
  restore cocok SHA-256; backup diubah sesudah backup ditolak.
- Rollback state: state diubah sesudah backup, lalu
  `restore --force` mengembalikan isi persis backup.
- Health: server lokal port bebas, `/api/health` menjawab, chat
  lokal median/p95 tercatat skrip uji; `remote_ok=false` dan
  `BLOCKED_NEEDS_BIG_MODEL` tanpa konfigurasi = degradasi jujur.
- Statis terukur: mentah 152.058 B, gzip 36.242 B (<150 KB terkompresi). Health drill: 44 ms, chat median 2,7 ms p95 13,6 ms (VM pengembang, bukan PC target). Backup drill SHA-256 17175b3e…c05 cocok sesudah restore/rollback state.

## Catatan CI

Workflow CI terpasang ke `.github/workflows/ci.yml` lewat web UI
sesi pemilik 23 Des 2026 (commit 05a96c9). Run pertama MERAH
4/4: `ModuleNotFoundError: pytest` pada 3 file tes lama basis
(test_audit_integrity, test_local_model_cpu, test_soul_accounts)
yang gaya pytest sehingga unittest tidak pernah menjalankannya.
Perbaikan: ketiganya dikonversi ke unittest stdlib murni (16 tes
nyata kini jalan, asersi dipertahankan), UI dirapikan + audit
tombol (docs/AUDIT-TOMBOL.md), bridge model besar tanpa API.
Tes lokal 150/150. Run Actions head da94c9c terbukti 4/4 hijau
23 Des 2026 dan PR #132 ter-merge ke branch basis (4496d163),
jadi butir 2 PASS untuk PR itu; setiap PR berikutnya dinilai dari
run head-nya sendiri, bukan dari tes lokal.
PR #133 ter-merge ke branch basis sebagai 15245012 dengan CI head
4/4, tetapi merge commit itu tidak memicu CI karena trigger push
lama tidak mencakup `StrategyG/RusaAi` (juga tidak `main`). PR ini
menambah keduanya; salinan persis workflow ada di
`docs/ci-workflow.yml` karena push `.github/workflows/` DITOLAK scope
token pada PR ini (HTTP 404 dengan file workflow; push 12 file lain
sukses) — status BLOCKED izin. Satu langkah pemilik lewat web UI:
salin isi `docs/ci-workflow.yml` ke `.github/workflows/ci.yml`
(branch PR ini atau basis), lalu CI jalan lagi. Status trigger push
basis/main: NOT VERIFIED sampai run nyata sesudah merge terlihat.

## Prosedur rollback

Kode: `git revert <commit>` pada branch (atau reset branch ke commit
sebelumnya atas perintah pemilik), lalu tes penuh + health. State:
backup dulu (`backup_state.py backup`), lalu
`restore --backup <file> --force`, verifikasi health + isi proyek.
Jangan rollback dengan menghapus state pengguna tanpa backup.

## Keputusan pemilik yang membuka gerbang tersisa

Merge PR, lisensi final, penyedia+key model besar, VPS Mode
Flow/endpoint MCP, uji PC i5/HP nyata, publikasi. Tanpa itu label
jujur tertinggi: pilot lokal siap uji, belum production-ready.

- Modul Gemini Neon terintegrasi 24 Des 2026 (analisis + coding,
  `docs/ANALISIS-GEMINI-NEON-RUSAAI-2026-12-24.md`): kunci
  antar-proses, dukungan klaim sitasi, token LAN rotasi/TTL, analisis
  lampiran teks — pustaka + 33 tes baru lulus sandbox Muse.
  Wiring jalur hidup selesai 24 Des 2026 (PR draft terpisah):
  token LAN TTL/rotasi/grace + URL baru tercetak, lampiran composer
  dianalisis sebelum kirim, dukungan isi sitasi sebagai penanda
  tambahan impor, kunci antar-proses untuk Windows/tanpa flock;
  probe HTTP + tes regresi wiring lulus. Bukti Windows/HP/PC target
  nyata tetap NOT VERIFIED.

## Urutan gerbang A-D (Gemini Neon Codelab, 24 Des 2026)

Dokumen: `docs/ANALISIS-GEMINI-CODELAB-RUSAAI-2026-12-24.md`.
Angka ambang uji tidak diubah.

- **Gerbang A — inti lokal + penguji eksternal:** PC i5 target lulus
  ambang tertulis, HP via LAN, putaran model besar 5 PDF kotor,
  cold install orang lain <=15 menit. Status: NOT VERIFIED.
- **Gerbang B — stabilisasi main:** penggantian pohon PR #136 hanya
  sesudah A PASS + persetujuan eksplisit pemilik. Status: BLOCKED A.
- **Gerbang C — legal minimum + deposit:** legal aliran data minimum
  dan deposit pilot refundable sebelum uang/data nyata diterima.
  Status: BLOCKED advokat/keputusan pemilik.
- **Gerbang D — Mode Flow opsional:** hanya bila pilot nyata
  membentur batas lokal; bukan gerbang wajib pilot lokal.
  Status: NOT VERIFIED, opsional.

Pagar CI PP-01/PP-02 terpasang: `ci/test_floor.json` ratchet minimum
269 tes, `scripts/cek_pagar_ci.py` menggagalkan file tes yatim, skip
tanpa allowlist beralasan, wiring e2e hilang, path VPS/bind publik
baru di luar allowlist, dan clean-boot hermetik gagal. Uji negatif
pagar ada di `tests/test_pagar_ci.py`.

Pemicu berhenti tertulis: teknis — kehilangan data, restore backup
gagal, akses tidak sah, kebocoran lintas pengguna; legal — aliran
data nyata tanpa dasar/review minimum; komersial — 0 komitmen
berbayar dari 8 calon pilot, atau biaya per pengguna melebihi harga
jual dua bulan berturut-turut. Berhenti adalah hasil eksperimen yang
sah, bukan kegagalan produk lokal.

## Kelayakan komersial (pendapat kedua ChatGPT, 24 Des 2026)

Dokumen: `docs/PENDAPAT-KEDUA-CHATGPT-KELAYAKAN-RUSAAI-2026-12-24.md`.
Vonis LANJUT BERSYARAT eksperimen, belum bisnis tervalidasi; pilot
lokal lanjut bersyarat menjual hasil kerja spesifik, OSS lanjut
terbatas, Mode Flow TUNDA (Gerbang D). Pembeli pertama konsultan
teknis/QA/compliance/analis independen; pekerjaan tabel bukti lintas
PDF. Eksperimen 14 hari 5 penguji segmen sama: cold install 4/5
<=15 menit, bridge mandiri 4/5, audit sitasi 100 klaim (dokumen
100%, halaman >=98%, dukungan >=95%, klaim penting tanpa bukti 0),
pakai ulang 3/5 dua hari, bayar pilot 2/5. Deposit bukan
revenue/retensi; retensi hanya pembayaran perpanjangan sadar.
Ambang teknis PC/HP tidak diubah oleh bagian ini. Status: NOT
VERIFIED seluruhnya — belum ada penguji/calon/pembayaran nyata;
menghubungi calon dan menerima uang menunggu persetujuan eksplisit
pemilik + legal minimum Gerbang C.

## Rubrik jalur Tier S (Gemini Neon + ChatGPT, 24 Des 2026)

Dokumen: `docs/RUBRIK-JALUR-TIER-S-RUSAAI-2026-12-24.md`.
Tier S = bukti eksternal, bukan tambah kode/tes: cold install
>=95% <=5 menit, soak 24 jam + 30 hari 0 korupsi, sitasi
>=98-99% palsu <=1%, tugas >=85-90% tanpa bantuan, waktu turun
>=50%, retensi D30 >=25% / organisasi >=60%, Sean Ellis >=40%,
100 MAU atau 10 organisasi pilot, >=15-30 pembeli non-kenalan,
refund <5%, margin >=75-85%, legal/SBOM/audit keamanan 0 temuan
kritis/tinggi. Posisi sekarang B- eksperimen / D bisnis; S
realistis 6-12 bulan lewat jalur 30/31-60/61-90 hari dan pemicu
berhenti hari 30/45/60/90. Status: NOT VERIFIED seluruhnya.
