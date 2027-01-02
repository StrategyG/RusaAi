# RusaAi • Prototipe lokal 0.3

Modul terpisah dari aplikasi Next.js dan server utama. Gunakan satu proses dan satu tab pada komputer lokal dengan data sintetis. Aplikasi ini tidak menghubungi Notion, layanan model atau MCP eksternal.

## Menjalankan

Dari direktori ini, gunakan Python 3.12 dalam virtual environment dengan dependensi di requirements.txt.

```sh
python -m pip install -r requirements.txt
export RUSA_DRAFT_KEY="$(python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')"
python app.py --simulate
```

Buat kunci sekali saja untuk basis data baru. Simpan secara aman di luar repo dan gunakan kunci yang sama pada restart. Kehilangan kunci membuat versi teks tidak dapat dipulihkan. Alias dan metadata tersimpan tanpa enkripsi. Hapus opsi --simulate untuk mode lokal tanpa adaptor. Buka http://127.0.0.1:8765 dan masukkan kode sekali pakai dari terminal. Setelah Kunci, mulai ulang proses untuk mendapat kode baru.

Tambah akun, tulis draf, simpan, hubungkan simulasi, cari halaman, tinjau lalu setujui. Worker berjalan tiap dua detik. Tautan simulator.invalid hanya merepresentasikan bukti simulasi dan tidak membuka jaringan. Blok dan revisi simulator hilang saat proses berakhir. Jalankan dengan --restore saat membuka salinan cadangan konsisten untuk pertama kali. Mode ini memblokir antrean lama dan menonaktifkan tulis penyedia secara persisten. Tidak ada deteksi otomatis salinan atau migrasi produksi.

## Pengujian

```sh
python -m unittest -v
node --check static/ui.js
python browser_check.py
```

Uji browser membutuhkan Python Playwright dan /usr/bin/chromium dengan port 8765 kosong. Hanya gunakan dalam lingkungan uji terisolasi. Skrip memakai profil sementara dan Chromium tanpa sandbox. Lihat [bukti lokal](QC.md).

## Batas pilot

Satu pemilik host dengan beberapa akun, sesi bersama antar tab, izin simulasi, skema alat statis dan penyimpanan kunci lewat lingkungan proses. Perlu host Android, Keystore, pemilih berkas Android, sesi berbatas waktu, pemetaan alat dari server tepercaya, validasi kontrak dan bukti penyedia nyata. Jangan mengganti simulator langsung dengan klien jaringan. Pisahkan I/O baca dari transaksi, terapkan batas waktu dan serialisasi keputusan kirim dengan pencabutan. Model sepenuhnya nonaktif. Audit hanya transisi pekerjaan, belum termasuk retensi dan durasi. Rencana kedaluwarsa ditolak saat validasi, tanpa pembersihan berkala. Belum ada prosedur pemulihan izin tulis pascarestore. Jangan gunakan untuk data produksi.
