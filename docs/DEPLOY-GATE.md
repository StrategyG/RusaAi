# Gerbang Layak Deploy RusaAi — definisi + status berbukti

Definisi ini tidak dilunakkan: label tertinggi yang boleh diklaim
hanya setinggi butir yang benar-benar PASS. "Layak deploy" penuh
menuntut SEMUA butir PASS; satu BLOCKED/NOT VERIFIED berarti belum
layak deploy penuh, apa pun label pemasarannya. Status di bawah
diperbarui per commit dengan bukti angka/perintah, bukan klaim.

| # | Butir gerbang | Kriteria PASS | Status | Bukti |
|---|---|---|---|---|
| 1 | Instal bersih clone segar | Pohon segar, Python >=3.10 stdlib, tes+health jalan tanpa state lama | PASS (staging bersih lokal) | Drill salinan bersih di bawah; clone GitHub segar di mesin target NOT VERIFIED |
| 2 | CI hijau | Workflow GitHub Actions hijau di head PR | BLOCKED | Lihat catatan CI di bawah |
| 3 | Tes penuh | `python3 -m unittest discover -s tests` 0 gagal | PASS lokal | Angka di bawah |
| 4 | Keamanan/pindai rahasia | `scripts/cek_rahasia.py` 0 temuan; bind loopback; token tidak ke browser | PASS | 0 temuan; tes UI/server |
| 5 | Backup+restore drill | Backup state uji, restore, hash+isi cocok; backup rusak ditolak | PASS | Drill CLI + tes otomatis |
| 6 | Rollback tertulis+teruji sebisanya | Prosedur kode+state tertulis; rollback state teruji | PASS sebisanya | Drill restore --force; rollback kode = revert commit (belum dieksekusi di remote) |
| 7 | Health check | `/api/health` nyata menjawab + field degradasi | PASS | Skrip uji + langkah CI |
| 8 | Degradasi jujur MCP/model/VPS mati | Tanpa endpoint: NOT VERIFIED/BLOCKED_NEEDS_BIG_MODEL, chat lokal tetap jalan, tidak hijau palsu | PASS | Health drill + tes |
| 9 | Dokumentasi jalan | README instal→jalan→uji + tautan payung StrategyG | PASS | README.md, README-APLIKASI.md |
| 10 | Lisensi dinyatakan apa adanya | Lisensi final diputuskan pemilik | BLOCKED | `LICENSE-NOTE.md`: belum diputuskan; belum boleh dijual |
| 11 | Uji PC i5/HP nyata | `scripts/uji_pc_hp.py` PASS di mesin target + audit visual | NOT VERIFIED | Menunggu user menjalankan di PC/HP |
| 12 | VPS Mode Flow + endpoint MCP | Endpoint+auth terbukti probe TERHUBUNG | NOT VERIFIED | Belum ada endpoint; degradasi partial_or_blocked |
| 13 | Model besar reasoning | Penyedia+key terkonfigurasi, finishing teruji | BLOCKED | BLOCKED_NEEDS_BIG_MODEL |
| 14 | Merge + publikasi | Perintah eksplisit pemilik | BLOCKED | PR draft; menunggu keputusan |

## Bukti drill (diperbarui saat commit ini dibuat)

- Tes penuh lokal: 112/112 lolos (`python3 -m unittest discover -s tests`), naik dari baseline 105; 7 tes baru celah deploy.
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

Workflow CI (salinan terverifikasi: `docs/ci-workflow.yml`, YAML
valid, perintah tes/health terbukti jalan lokal persis) menjalankan
pindai rahasia, tes penuh Python 3.10+3.12, dan health check, tanpa
secret. Pemasangan ke `.github/workflows/ci.yml` lewat PAT scope
`repo` ditolak GitHub (HTTP 404 pada create-tree, 23 Des 2026) —
butir 2 BLOCKED sampai dipasang lewat jalur sah persis ini: buka
repo StrategyG/RusaAi di web UI sesi pemilik → branch
feat/rusaai-webapp-v1.7.0 → Add file → Create new file →
`.github/workflows/ci.yml` → tempel isi `docs/ci-workflow.yml` →
commit ke branch itu (atau token ber-scope `workflow`). Sesudah itu
run Actions harus hijau; jangan klaim CI hijau dari tes lokal.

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
