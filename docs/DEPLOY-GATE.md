# Gerbang Layak Deploy RusaAi — definisi + status berbukti

Definisi ini tidak dilunakkan: label tertinggi yang boleh diklaim
hanya setinggi butir yang benar-benar PASS. "Layak deploy" penuh
menuntut SEMUA butir PASS; satu BLOCKED/NOT VERIFIED berarti belum
layak deploy penuh, apa pun label pemasarannya. Status di bawah
diperbarui per commit dengan bukti angka/perintah, bukan klaim.

| # | Butir gerbang | Kriteria PASS | Status | Bukti |
|---|---|---|---|---|
| 1 | Instal bersih clone segar | Pohon segar, Python >=3.10 stdlib, tes+health jalan tanpa state lama | PASS (staging bersih lokal) | Drill salinan bersih di bawah; clone GitHub segar di mesin target NOT VERIFIED |
| 2 | CI hijau | Workflow GitHub Actions hijau di head PR | PASS (PR #132) | Head da94c9c CI 4/4 hijau 23 Des, merge 4496d163 ke branch basis; PR perbaikan berikutnya wajib hijau lagi sebelum merge |
| 3 | Tes penuh | `python3 -m unittest discover -s tests` 0 gagal | PASS lokal | Angka di bawah |
| 4 | Keamanan/pindai rahasia | `scripts/cek_rahasia.py` 0 temuan; bind loopback bawaan; LAN opt-in wajib token; token MCP tidak ke browser | PASS | 0 temuan; tes UI/server |
| 5 | Backup+restore drill | Backup state uji, restore, hash+isi cocok; backup rusak ditolak | PASS | Drill CLI + tes otomatis |
| 6 | Rollback tertulis+teruji sebisanya | Prosedur kode+state tertulis; rollback state teruji | PASS sebisanya | Drill restore --force; rollback kode = revert commit (belum dieksekusi di remote) |
| 7 | Health check | `/api/health` nyata menjawab + field degradasi | PASS | Skrip uji + langkah CI |
| 8 | Degradasi jujur MCP/model/VPS mati | Tanpa endpoint: NOT VERIFIED/BLOCKED_NEEDS_BIG_MODEL, chat lokal tetap jalan, tidak hijau palsu | PASS | Health drill + tes |
| 9 | Dokumentasi jalan | README instal→jalan→uji + tautan payung StrategyG | PASS | README.md, README-APLIKASI.md |
| 10 | Lisensi dinyatakan apa adanya | Lisensi final diputuskan pemilik | BLOCKED | `LICENSE-NOTE.md`: belum diputuskan; belum boleh dijual |
| 11 | Uji PC i5/HP nyata | `scripts/uji_pc_hp.py` PASS di mesin target + audit visual | NOT VERIFIED | Menunggu user menjalankan di PC/HP |
| 12 | VPS Mode Flow + endpoint MCP | Endpoint+auth terbukti probe TERHUBUNG | NOT VERIFIED | Belum ada endpoint; degradasi partial_or_blocked |
| 13 | Model besar reasoning | Jalur manual tanpa API terbukti satu putaran nyata user (ChatGPT/Claude/Gemini) | NOT VERIFIED | Bridge manual terbangun+teruji fixture; belum ada impor nyata; jalur env/API tetap BLOCKED_NEEDS_BIG_MODEL |
| 14 | Merge + publikasi | Perintah eksplisit pemilik | BLOCKED | PR draft; menunggu keputusan |

## Bukti drill (diperbarui saat commit ini dibuat)

- Tes penuh lokal: 166/166 lolos 23 Des malam (`python3 -m unittest discover -s tests`, termasuk 16 tes regresi LAN/prefs/label/state-rusak/audit P0-P1). Pindai rahasia 0 temuan. Matriks fitur: `docs/MATRIKS-FITUR.md`.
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
