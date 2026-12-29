# RusaAi 3.50 — hardening pasca QC 3.49
**Kandidat pilot. Bukan sertifikasi production atau kesetaraan Dot.**

## Perbaikan sumber
- Mesin lokal memakai sesi KV baru setiap giliran, snapshot konteks chat aktif (maksimum dua pasangan selesai), dan ingatan terbatas. Tidak membawa cache tersembunyi dari chat lain. Chat sementara mendapat konteks percakapannya sendiri di RAM saja.
- Tokenizer asli MediaPipe 0.10.29 menghitung prompt. Cadangan respons dan token khusus dijaga; riwayat lalu ingatan dilepas bila terlalu panjang; pesan pengguna tidak dipotong diam-diam, kapasitas berlebih ditolak. Delimiter ChatML dari data tidak diteruskan mentah sebagai role baru. Ini bukan klaim kebal prompt injection.
- Executor model menunggu Future native selesai, termasuk saat Stop, sebelum sesi ditutup/di-reset atau pekerjaan lain memakai mesin. Cancel berjalan pada executor terpisah dengan identitas generasi, hasil kedaluwarsa tidak masuk UI/statistik/percakapan. Durasi monotonic dan cap jawaban final juga berlaku bila chunk terakhir melebihi cap.
- Guard lokal memeriksa ruang ekstraksi model (650 MB), RAM sangat sempit (<256 MB tersedia atau OS lowMemory), suhu baterai >=45 C, baterai <=5% jika tidak mengisi. Pesan tetap draf bila preflight menolak pada awal kirim. Nilai tidak diketahui tidak dianggap gagal; batas ini kebijakan konservatif, bukan hasil benchmark HP.
- Cache/Drive RAG hanya diterima bila manifest persis sama dengan manifest terbundel (yang dipin independen pada build release); cache dibaca dengan cap sebelum parsing. Tidak ada corpus dummy atau pin palsu.
- Proaktif default off bila belum ada pilihan; consent tersimpan dievaluasi pada alarm receiver. Config rusak ditolak, mencabut Proaktif menghapus izin Heartbeat dan jadwal check-in, interval Heartbeat berbeda memerlukan persetujuan baru pada profil/import. Alarm eksplisit milik user tidak dibatalkan oleh setting proaktif.
- Colab gratis tetap interaktif/manually approve, copy, paste. Tidak ada VPS berbayar, provisioning, login otomatis, atau pengiriman isi chat diam-diam.

## Uji penerimaan yang dapat dieksekusi
`cd android-ondevice && bash test/run-jvm.sh`: 1687 regresi, statistik 45,
tindak lanjut 47, HTTP 56, prompt 15, resource/RAG/consent 25.
`python3 test/ui-contract344.py`: 59 assertion sumber (bukan screenshot).
Gerbang signing fixture 5/5; owner signing tidak tersedia dan harus gagal.
`python3 scripts/qc-hp-rusaai350.py --self-test` dari root: 9/9 fixture parser/preflight.
Uji fisik setelah APK pilot terpasang pada HP uji terpisah (bukan data produksi):
```sh
adb devices -l
# Nyalakan mode pesawat dan matikan WiFi sendiri; jangan uninstall APK lama.
python3 scripts/qc-hp-rusaai350.py --serial SERIAL_UJI --isolated-test-device --out qc-hp.json
```
Script hanya menjalankan app, mengetik tiga prompt sintetis, membaca metadata
real dan RAM/daya. Tidak mengubah pengaturan, memasang app, menghapus data,
login, atau mengunggah log. Fixture lulus tidak sama dengan uji fisik.

## Release gate yang tidak boleh dilewati
- Build Android dan replay UI/inference dari commit final; runtime emulator tidak membuktikan HP asli.
- Matriks perangkat ARM64 fisik API 26/30/33/35, font/landscape/TalkBack, 10 cold/warm turn dengan Stop, pemisahan antar chat sementara dan normal, verifikasi baterai/RAM/suhu, Doze/alarm dan migrasi.
- Manifest serta shard PCKB v6 resmi; tidak ditemukan dalam checkout maupun pencarian nama Library. Tidak mengganti benchmark resmi dengan fixture sintetis.
- Owner release signing dengan sertifikat APK asal yang telah disetujui, tanpa memasukkan key/password ke repo/chat.
- Hasil kualitas jawaban Qwen 0.5B, keamanan dan privasi menyeluruh memerlukan acceptance eksplisit. Semua hasil harus jujur.

## Bukti final — 30 Desember 2026 WIB
Commit aplikasi final cfe4c2f1f1cae3ebe9dffab268ce1ade90801d13.
- [Android CI final 5/5 job lulus](https://github.com/StrategyG/RusaAi/actions/runs/52585684634): source Debug build, lint 0 error/326 warning; native UI 6/6, existing smoke 7/7, Flow 8/8, VPS 8/8 fixture, Colab 4/4. JVM 1687, 45, 47, 56, 15, 25 assertion sesuai suite di atas; UI source 59/59; signing fixture 5/5.
- [Runtime APK final](https://github.com/StrategyG/RusaAi/actions/runs/52585684520): ARM64 translated Android 15, install version 64, ekstraksi model 546660344 byte, offline 2/2 respons nyata, 89,2 dan 78,1 detik. Pertanyaan aritmetika "dua ditambah tiga" menghasilkan "5"; pertanyaan deskriptif tentang rusa masih menghasilkan beberapa kalimat tidak akurat. Jadi kualitas belum lulus. Durasi emulator bukan benchmark HP asli.
- Artifact ZIP ID 18171058999, SHA-256 108c36d5ec09e280ef45df64c054eec133f69873d4a082b75bd6510014084a4d, 458518366 byte. Diunduh kembali, CRC dan satu-satunya APK cocok.
- APK SHA-256 d7ab90b177a6b282cbce2b2ba04d873183cac2467143950202b2124c447a23e4, 576646631 byte. APK exact dari build dan runtime CI, debug sign v2/v3, zipalign 16 KB lulus. Tidak kompatibel sebagai upgrade bila sertifikat lama berbeda.
- Bukti runtime artifact 18172173927, SHA-256 59488d5af4620813fb85fe87113fc1928fd67c42d069c48da2cb10469e8e8977.
- Baseline 3.49 Android 11 translated crash belum terselesaikan melalui uji ARM64 asli; gateway RAG/owner signing, daya, migrasi, aksesibilitas dan HP fisik masih **BLOCKED/NOT VERIFIED**.
