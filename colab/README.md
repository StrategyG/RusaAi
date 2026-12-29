# RusaAi gratis, Colab interaktif (bukan VPS)
Pilihan pengguna 29 Desember 2026: tanpa VM berbayar. Gunakan notebook
[RusaAi_Gratis_Interaktif.ipynb](RusaAi_Gratis_Interaktif.ipynb) pada
[colab.research.google.com](https://colab.research.google.com/). Upload
notebook sendiri jika tautan GitHub tidak dapat dibuka; login Google
dan Run dilakukan oleh pemilik. Model CPU Qwen2.5-0.5B-Instruct GGUF
resmi dipin SHA-256. Tidak ada tunnel, layanan web eksternal, otomatisasi
login, keep-alive atau 24 jam, sesuai [FAQ Colab](https://research.google.com/colaboratory/intl/id/faq.html).
Salin hanya teks yang dipilih pengguna, tempel pada sel 4 dan Run.
Salin hasil yang telah diperiksa ke RusaAi secara manual. Colab
adalah cloud Google, bukan pemrosesan privat di HP.

## Bukti QC 29 Desember 2026
Notebook aktual dieksekusi secara berurutan pada Linux lokal dengan
llama-cpp-python 0.3.18 dibangun dari sumber dan GGUF publisher yang
telah diunduh dan diverifikasi. Instalasi/unduhan dilewati **oleh sel
itu sendiri** karena runtime/model sudah terpasang dan cocok pin.
Enam sel JSON valid, semua kode Python lolos parsing.
Output nyata:

    Runtime CPU siap: 0.3.18
    PASS notebook cell 1
    Model resmi terverifikasi: 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db
    PASS notebook cell 2
    Uji inferensi: 5
    Siap untuk satu pesan interaktif. Jawaban tidak diverifikasi otomatis.
    PASS notebook cell 3
    Isi kolom pesan lalu Run sel ini; tidak ada permintaan otomatis.
    PASS notebook cell 4
    PASS empty prompt no inference
    HASIL COLAB (periksa dan salin manual):
    7
    PASS actual manual inference
    PASS long prompt rejected
    Model dibebaskan. Bersihkan output notebook bila perlu, lalu Disconnect runtime dari menu Colab.
    PASS cleanup
    NOTEBOOK REAL CPU TEST PASS; local Python, no Google account or Colab live

Test synthetic: 2+3 = 5, 4+3 = 7. Context model 2048 token, output
maks 256. Belum ada uji runtime Colab Google nyata, login akun, atau
jaminan keberlanjutan sesi. Free Colab bukan VPS dan tidak digunakan
untuk backend APK jarak jauh. Tidak ada biaya yang dibuat.

## Mode Flow 3.52 — lanjutkan proyek dari Drive
[Buka notebook pemulihan proyek](https://colab.research.google.com/github/StrategyG/RusaAi/blob/462746f3c14efd3a58192b81b3c3a82b345a8b72/colab/RusaAi_Flow_Checkpoint.ipynb).
Dari APK 3.52: + → Colab gratis (interaktif) → Lanjutkan / buat proyek (Drive),
atau Mode Flow → Lanjutkan proyek · Drive. Login/izin Drive dan Run manual.
Buat proyek dengan ID unik dan urutan pekerjaan. Gunakan tindakan "Buat draf AI"
untuk menyimpan hasil Qwen CPU sebagai draf, "Simpan progres" untuk menyimpan
artefak teks/ID tugas A2A, dan "Selesaikan tahap" setelah bukti diperiksa.
Tugas selesai tidak ditimpa. Memulihkan proyek menggunakan ID yang sama, bukan
membuat ulang. Drive terpasang di MyDrive/RusaAi_Flow. Hanya satu runtime penulis.
Checkpoint merupakan file JSON generasi unik dengan checksum, rantai dan
pembacaan ulang; hasil hanya terkonfirmasi setelah ditulis dan terbaca kembali
(sinkronisasi cloud tetap tidak dijamin). Tidak menjalankan kembali tugas
eksternal secara otomatis. Apabila terputus sebelum hasil tersimpan, tahap
yang belum tersimpan perlu dilanjutkan/diulang setelah pemeriksaan.
Kredensial, chat dan proyek privat di APK tidak diekspor secara otomatis.
Artefak teks dibatasi 16.000 karakter per tugas, bukti 4.000; gunakan
referensi Drive/GitHub untuk file besar. Tidak ada eksekusi shell dari teks,
integrasi A2A langsung, VPS atau login otomatis.

Uji lokal yang dapat diulang: `python3 colab/test_checkpoint352.py`.
