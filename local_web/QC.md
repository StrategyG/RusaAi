# Bukti prototipe 0.3

Build sumber pada commit yang memuat laporan ini, basis a46b339. Linux x86_64, Python 3.12, Flask, SQLite, Chromium headless 360 px tema gelap. Perintah dari local_web. Hasil uji tersanitasi di [hasil.txt](hasil.txt). U berarti python -m unittest -v dengan nama test_Cxx kecuali dinyatakan lain. B berarti python browser_check.py. Data awal U berupa akun A, draf note v1, koneksi sim demo p42, kecuali pengaturan tambahan dalam tes. Hitungan tulis adalah panggilan adaptor simulasi pada skenario terkait. Tidak ada panggilan penyedia eksternal.

| ID | Uji | Hasil aktual | Tulis |
|---|---|---|---|
| C01 | B | Editor dan akun aktif tanpa adaptor, nol permintaan eksternal teramati | 0 |
| C02 | U | Core baru membaca next v2 | 0 |
| C03 | U | Simpan kedua dari v1 ditolak VERSION_CONFLICT | 0 |
| C04 | U | B menerima 404 untuk draf dan job A | 0 |
| C05 | B | Respons pencarian ditahan sampai B aktif, daftar B kosong | 0 saat pencarian |
| C06 | U | Workspace berubah, BLOCKED | 0 |
| C07 | U | Pergantian skema memblokir job dan pratinjau baru | 0 |
| C08 | U | Pencarian aktif, append nonaktif, rencana 403 | 0 |
| C09 | B | Markup dan instruksi tampil literal, tanpa permintaan eksternal | 0 sebelum persetujuan |
| C10 | U | REJECTED lalu 409, daftar kosong | 0 |
| C11 | U | +300 detik PLAN_EXPIRED | 0 |
| C12 | U | +299 disetujui, +300 BLOCKED | 0 |
| C13 | U | Revisi berubah dan edit v2 masing-masing BLOCKED | 0 |
| C14 | U | Dua klien bersamaan menerima satu ID | 0 sebelum worker |
| C15 | U | Kunci sama dan fingerprint berbeda menghasilkan 409 IDEMPOTENCY_CONFLICT | 0 |
| C16 | U | Dua thread worker, SUCCEEDED | 1 |
| C17 | U | CANCELLED sebelum klaim | 0 |
| C18 | U | SystemExit setelah klaim, setelah restart UNKNOWN | 0 |
| C19 | U | VERIFYING lalu SUCCEEDED dengan URL HTTPS simulasi | 1 |
| C20 | U | Blok tercatat, timeout, rekonsiliasi UNKNOWN | 1 |
| C21 | U | Blok identik tanpa ID hasil tetap UNKNOWN | 1 |
| C22 | U test_C22_W08 | Salinan DB, BLOCKED RESTORED_SNAPSHOT dan mode baca saja | 0 |
| C23 | U test_C23_W06 | Host, Origin asing/null dan CSRF salah masing-masing 403 | 0 |
| C24 | U | Pencabutan saat QUEUED menghasilkan BLOCKED | 0 |
| C25 | U | Penanda sintetis tidak ada di dump SQLite termasuk audit. Payload model aktif belum dapat diuji | 1 |
| C26 | U dan B | FAILED PROVIDER_QUOTA, isi draf dan hasil unduh identik | 1 per uji |

C01–C24 dan C26 lulus pada ruang lingkup prototipe. C25 parsial. Belum ada bukti ke perangkat Android atau penyedia nyata. Hasil QC dokumen 29/29 tidak dihitung sebagai penerimaan aplikasi.

W01, W03–W08 diuji lokal. W05 memakai proses anak yang dihentikan dengan transaksi SQLite terbuka. W02 hanya memeriksa kunci dan reload, belum navigasi kembali. N01 mengukur lebar halaman saat tinjauan, N05 menguji reset. N02, N03 dan N04 belum diverifikasi lengkap. Profil performa bagian 13 belum diukur. Gerbang 100% tetap tertutup.
