# Ketahanan Task Engine + Scheduler (23 Des 2026)

Uji nyata: `tests/test_webapp_ketahanan_task.py` (16 tes). Setiap
skenario di bawah dibuktikan gagal pada kode sebelum perbaikan
(reproduksi), lalu PASS sesudahnya.

| Skenario | Perilaku lama (cacat terbukti) | Perilaku sekarang |
|---|---|---|
| Tick bersamaan slot sama | Processor jalan 2x, 2 catatan PASS | Klaim in-flight atomik per jadwal+slot+attempt; tick lain `deduplicated`, 1 eksekusi, 1 catatan final |
| Scheduler saat WIP penuh | BLOCKED **final**, jadwal menyerah; tugas terpromosi `running` tanpa pemroses (orphan) | BLOCKED **non-final** `waiting_queue`, jadwal cek ulang tiap 5 dtk (`pending_retry.kind=queue`) sampai tugas diproses lalu PASS final; satu catatan antre per slot, diperbarui di tempat |
| Scheduler saat inferensi sibuk | Sama: BLOCKED final + orphan sesudah inferensi bebas | Menunggu antrean yang sama; sesudah bebas tugas terpromosi dan tick berikutnya memproses |
| Run-now saat antre | BLOCKED final, token idempotensi acak tiap panggilan | Menunggu antrean; token manual persisten di `pending_retry`, tick memproses tugas yang sama, slot jadwal tidak dimajukan |
| Cancel tengah proses | `process_task` melempar `ValueError: transisi tidak sah canceled -> review`; scheduler mencatat FAIL lalu retry slot yang dibatalkan | Hasil processor dibuang (`superseded`/`canceled`), status operator menang; scheduler BLOCKED final, tidak di-retry |
| Worker gagal, retry | Tugas retry langsung terpromosi `running` dan menahan slot WIP selama backoff | Tugas `queued` antre-retry (slot bebas); `process_task` mengklaim ulang antre-retry/antre-inferensi bila slot WIP bebas |
| Restart tengah antrean | `running` -> `blocked` (benar) tetapi `queued` tetap antre padahal slot WIP kosong | Pemulihan restart + payload/assign mempromosikan antrean mengisi slot bebas; antre-inferensi lama dibersihkan bila inferensi tidak aktif |
| Restart tengah eksekusi scheduler | Tugas `blocked` pemulihan; tick berikutnya FAIL (proses tugas blocked) | Tick me-retry tugas yang sama (`retry operator sesudah restart`) lalu memproses; idempotensi slot tetap satu tugas |
| Worker dibunuh (SIGKILL) tengah proses | — | Restart server nyata: tugas yang diproses `blocked` beralasan, antrean terpromosi, status API `/api/tasks` sama persis dengan disk |
| Dua proses, state sama | Lost-update: 30 assign bersamaan dari 2 proses hanya 14 tersimpan | `features.state_lock()`: kunci antar-thread + `flock` antar-proses untuk segmen muat-ubah-simpan task engine, scheduler, preferensi plugin/skill, `assign_agent` proyek, audit mention, Mode Flow; 30/30 tersimpan. `flock` dilepas OS saat proses dibunuh (tidak ada kunci basi) |
| State korup | Backup `.corrupt-<detik>` saling menimpa isi berbeda pada detik sama; JSON sah bertipe salah membuat API crash (`AttributeError`) | Backup `state.json.corrupt-<hash isi>` unik per isi, tidak ditimpa/digandakan; bagian state bertipe salah disanitasi (diganti kosong/entri tanpa id dibuang), API tetap menjawab |
| Dependency selesai via QC | Tugas dependent tetap `queued` sampai operasi lain mempromosikan | `qc_review` mempromosikan antrean sesudah vonis |
| Tugas manual terpromosi | Tidak ada tombol proses di UI sesudah antre (orphan manual) | Kartu tugas worker menampilkan `waiting_for` + tombol **Proses tugas** untuk `berjalan`/antre-retry/antre-inferensi |

## Batas residual (jujur, belum terverifikasi/ditangani)

- **Windows**: tanpa `fcntl`, `state_lock` hanya kunci antar-thread
  dalam satu proses; dua instans Windows pada state sama masih bisa
  lost-update. POSIX (Linux/macOS) terverifikasi tes dua proses.
- Mutator state di luar jalur di atas (mis. edit proyek/template/
  paket model besar manual) belum semuanya memakai `state_lock`;
  edit bersamaan modul itu vs scheduler masih bisa lost-update.
  Jalur API satu instans terserialisasi `_API_LOCK`.
- Jadwal yang **dijeda/dihapus** selagi menunggu antrean: tugasnya
  tetap di task engine (terlihat, bisa diproses manual dari UI),
  tetapi scheduler tidak lagi memprosesnya sampai jadwal diaktifkan
  lagi (hapus = tidak ada yang memproses otomatis).
- Timeout processor: thread processor tidak bisa dibunuh paksa;
  hasil yang melewati batas dibuang dan dicatat timeout, tetapi
  processor-nya sendiri berjalan sampai selesai di latar.
- Crash tepat di tengah processor orchestrator (tanpa tugas worker):
  slot belum tercatat final, tick sesudah restart mengeksekusi ulang
  (at-least-once). Processor orchestrator deterministik lokal tanpa
  efek samping eksternal; tugas worker/agent proyek dilindungi kunci
  idempotensi slot.
- Antrean WIP yang tidak pernah bebas (tugas `running` manual tidak
  pernah diproses/dibatalkan) membuat jadwal menunggu tanpa batas
  waktu; statusnya terlihat `waiting_queue`/BLOCKED non-final,
  bukan PASS/FAIL palsu.
