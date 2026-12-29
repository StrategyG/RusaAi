# QC Colab nyata RusaAi 3.49 – 30 Desember 2026 (WIB)

Notebook GitHub commit 6336cf8638a9e99d2f978e4a368dca91626132cb dibuka di Google Colab. Pemilik login sendiri. Runtime Python 3 CPU Google Compute Engine, RAM 12,67 GB dan disk 107,72 GB. Tidak ada langganan, GPU berbayar, tunneling, atau cloud worker tetap.

## Hasil pengujian nyata (7/7 PASS)
1. Notebook tampil lengkap dan runtime CPU asli berhasil tersambung.
2. Sel 1 instalasi llama-cpp-python 0.3.18 dari source berhasil (sekitar 6 menit; output menyatakan instalasi selesai). Import dikonfirmasi oleh inferensi sel 3.
3. Sel 2 unduh model 491.400.032 byte, SHA256 resmi: 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db. Output terverifikasi; waktu sel 3 detik.
4. Sel 3 muat model CPU dan uji nyata: 2+3 → 5. Waktu sel 1 detik. Peringatan n_ctx_seq 2048 < 32768 adalah batas konfigurasi yang disengaja.
5. Sel 4 pesan kosong: "Isi kolom pesan lalu Run sel ini; tidak ada permintaan otomatis."
6. Sel 4 pesan sintetis "Jawab angka saja: 4 + 3 = ?" → output "HASIL COLAB (periksa dan salin manual): 7", waktu sel ditampilkan 0 detik (dibulatkan).
7. Sel 5 model dibebaskan, kemudian runtime sementara yang dibuat untuk test ini di-disconnect dan dihapus. UI kembali Reconnect; output uji tetap terlihat. Tidak ada perubahan notebook disimpan ke GitHub dari browser.

Notebook Colab gratis tervalidasi live untuk kasus uji tersebut. APK 3.49 workflow salin dan tempel sebelumnya diuji native emulator 4/4 di CI #28, tetapi transfer aktual dari APK ARM64 fisik dengan Colab belum dilakukan. Codespaces/Codex tidak terhubung; login GitHub dibatalkan, dan tidak ada resource baru dibuat. Release production tetap memerlukan testing APK fisik, RAG dan signing release.
