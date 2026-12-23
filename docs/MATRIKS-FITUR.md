# Matriks Fitur RusaAi — audit semua fitur 23 Des 2026

Basis: commit merge branch basis `15245012` (PR #133 ter-merge; sebelumnya 4496d163). Metode: telusur kode/UI
nyata + server lokal dijalankan + probe HTTP end-to-end + tes penuh.
Status akhir hanya PASS bila terbukti jalan; fixture/stub berlabel
tes bukan bukti production.

| Fitur | Status awal | Bukti | Status akhir |
|---|---|---|---|
| Chat orchestrator (routing+policy deterministik) | PASS | Probe `POST /api/chat` 200; kosong 400 jujur; eval120 120/120 | PASS |
| Worker/agent sub-chat, WIP≤3, 1 inferensi | PASS | Buat worker, assign, process 200; tes workers | PASS |
| Task engine/state machine + retry/cancel/transition | PASS backend, tanpa UI aksi | Endpoint + tes tasks; panel kanan baca-saja | PASS (backend) |
| Jadwal autonomus + target agent proyek + run-now | PASS | Buat pola harian 200, run-now 200; tes schedules | PASS |
| Template tugas/worker/jadwal/proyek/prompt/agent + ekspor/impor | PASS | Buat+duplikat 200; ekspor 200; tes templates | PASS |
| Chat Project: upload sumber, indeks, isolasi, chat terintegrasi | PASS | Upload teks terindeks, chat menjawab dari sumber; tes projects/PDF sitasi halaman | PASS |
| Buat Agent AI proyek (usulkan/buat/tugaskan) | PASS | Suggest+create 200; tes agents | PASS |
| Mention @agent/@plugin/@skill | PASS terbatas | Katalog+resolve 200; chip bisa basi (dicatat) | PASS |
| Plugin MCP terpisah (saklar + probe) | PASS jujur | Toggle 200; tanpa endpoint NOT VERIFIED | PASS (degradasi jujur) |
| Skill lokal (daftar/cari/detail/saklar) | PASS | 71 skill terbaca; detail+toggle tes | PASS |
| Dashboard (health/info/route/policy/manifest/biaya/eval) | Manifest FAIL basi | `/api/manifest` ok:false → diperbaiki, kini ok:true 71 entri | PASS |
| Pustaka/template UI | PASS | CRUD UI + endpoint | PASS |
| Pencarian (riwayat/skill/proyek) | PASS | Search proyek GET 200; skill debounce | PASS |
| Sesuaikan/pengaturan | Tipis | Kepadatan/gerak/hapus lokal jalan; label apa adanya | PASS terbatas |
| Panel kanan opsional | PASS baca-saja | Tugas/sumber/status; tanpa aksi | PASS terbatas |
| Composer + (kamera/foto/file/plugin/think) | PASS terbatas | Lampiran teks dianalisis isi sebelum kirim (terbaca/terpotong/ditolak + alasan di UI, pratinjau disertakan); gambar/PDF/biner tidak diklaim dianalisis teks | PASS terbatas |
| Clipboard/share | Gagal di konteks non-secure | Fallback textarea ditambah | PASS (fallback) |
| Model reasoning (level) | PASS | Level lokal/standar/lebih besar; env API BLOCKED jujur | PASS |
| Bridge model besar tanpa API (paket/redaksi/impor/audit) | Label mengklaim "terhubung terbukti" | Paket+impor fixture 200; label diganti "impor manual terbukti" | PASS alur lokal; NOT VERIFIED putaran nyata user |
| Mode Lokal | PASS | Semua lokal jalan tanpa endpoint | PASS |
| Mode Flow premium (panel/probe/degradasi) | NOT VERIFIED | Probe fixture loopback tes PASS; endpoint VPS nyata belum ada | NOT VERIFIED (menunggu endpoint VPS) |
| Backup/restore/rollback state | PASS | Drill CLI hash cocok, restore persis | PASS |
| Health | Mencampur inti+opsional | `core_ok`+`optional_missing`+`summary` ditambah | PASS |
| Akses HP via LAN | FAIL (loopback saja) | Mode `--lan` opt-in ber-token + cookie HttpOnly + tes 401/200 | PASS kode+tes; NOT VERIFIED HP nyata |
| `/api/prefs` | Mengembalikan seluruh state | Dibatasi subset plugins/skills/flow_mode/ui | PASS |
| Anti double-submit + timeout UI | FAIL senyap | `api()` timeout 20 dtk + error jujur; `busy()`; guard Enter chat | PASS |
| Windows import (fcntl) | FAIL total di Windows | Fallback kunci thread bila fcntl absen; tes mock | PASS kode; NOT VERIFIED mesin Windows |
| Konkurensi state (lost-update) | 2/20 tersimpan | Lock API serial + fsync/0600/tmp unik; tes 20 create = 20 | PASS |
| State korup | Wipe diam-diam | Karantina `.corrupt-<ts>` + tes | PASS |
| Process tugas ganda | Macet permanen | Klaim atomik per tugas + bersihkan antre inferensi semua jalur | PASS |
| Sanitasi respons | Preview gambar rusak | data URL utuh, path hanya token path-like; tes | PASS |
| Jadwal start_at raksasa | Racuni state | Validasi epoch 2000-2100 + finite; tes | PASS |
| QC/jadwal perlu persetujuan | Lolos PASS | QC wajib DIIZINKAN; run BLOCKED | PASS |
| Probe Flow basi | Premium palsu | TTL 120 dtk; tes | PASS |
| DNS rebinding (Host asing) | Terbuka | Host check 403; tes | PASS |
| Restore tanpa sidecar hash | Diterima | Ditolak; tes | PASS |
| Composer di worker-view | Terasa mati | Composer disembunyikan di worker-view, kembali di orchestrator | PASS |

## Yang masih belum terbukti (bukan kegagalan kode lokal)

- **NOT VERIFIED**: uji PC i5/HP nyata (paket uji siap), endpoint+auth
  VPS Mode Flow nyata, satu putaran model besar manual oleh user,
  model GGUF lokal di mesin target, Android native (belum ada).
- **BLOCKED keputusan pemilik**: merge ke `main`, lisensi final,
  publikasi/rilis.

| CI trigger push basis/main | FAIL (merge 15245012 tanpa run CI) | Trigger lama hanya feat/**/fix/**/integrasi-**; kini + main + StrategyG/RusaAi + pull_request, YAML valid + tes regresi | PASS kode; NOT VERIFIED run push nyata sesudah merge PR ini |
| Soak/performa beban berulang | Belum ada | `scripts/soak_proxy_vm.py --rounds 200`: 1.672 request, 13,94 dtk, 0 error, p50 7,0/p95 14,53 ms, RSS 23,99→27,73 MB, backup-restore tengah jalan utuh (`docs/SOAK-PROXY-VM-2026-12-23.json`) | PASS proxy VM; NOT VERIFIED PC i5/HP |
| Launcher Windows satu klik | Jalan tanpa uji/LAN | `JALANKAN-APLIKASI.bat`: cek Python ≥3.10, uji cepat + laporan-uji.json, server LAN + petunjuk URL HP; tes regresi isi launcher | PASS kode; NOT VERIFIED mesin Windows |
| Instruksi HP + formulir laporan | Panjang, tanpa formulir | `docs/UJI-HP-LAN-SINGKAT.md` (8 baris) + `LAPORAN-HASIL-UJI.txt` | PASS dokumen; NOT VERIFIED HP nyata |
