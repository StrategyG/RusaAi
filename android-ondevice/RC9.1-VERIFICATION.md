# RusaAi Bisnis 3.61 RC9.1 · hasil pengujian

**Kandidat internal, bukan rilis produksi.** Paket terpisah
`id.rusaai.ondevice.bisnis.rc160i1` (kode 85). Jangan menghapus aplikasi lama
atau memasukkan data akun asli ke versi uji. Perubahan ini melanjutkan
[RC7](RC7-VERIFICATION.md) dan menyertakan pemilih menu lokal dari RC8.

## Perilaku dari chat

Ketik `@tepat` diikuti kebutuhan. Aplikasi hanya mengolah pesan itu:
menyarankan menu, menyalin satu nilai, mengecek kelengkapan isian, atau
menyusun draf. Saran menu tidak membuka brankas dan tidak menjalankan aksi.

| Contoh | Hasil yang diharapkan |
| --- | --- |
| `@tepat Hitung 256 - 123` | Sarankan `@hitung`, bukan menganggap dua operand pendek sebagai kode rahasia. |
| `@tepat Cek laba sesudah biaya kirim` | Sarankan `@presisi`, bukan aksi mengirim. |
| `@tepat Cara membuka akun baru untuk toko` | Sarankan `@platform`. |
| `@tepat daftar akun dan lihat akses` | Minta klarifikasi. |
| `@tepat Lihat folder buku tanpa impor` | Sarankan pratinjau, tanpa impor. |

Aturan lokal dan pengklasifikasi menu tidak mengubah bobot Qwen.
Permintaan ambigu, nilai ganda dan masukan sensitif dalam rangkaian uji
harus memicu klarifikasi. Hasil ini tidak menjamin semua bentuk data
sensitif terdeteksi.

## Ulangi dari direktori android-ondevice

Gunakan Bash, Python 3.11+ dan JDK 17 atau 21. Tidak perlu kunci, jaringan
eksternal, akun, Android SDK, model generatif atau ponsel untuk langkah ini.

```sh
bash test/run-jvm.sh
python3 qa-rc91/check.py
python3 test/ui-contract344.py
python3 test/device-smoke.py --self-test
python3 test/png-icon-qc.py
bash test/test-signing-gate.sh
```

- Uji logika: 1.698 lulus, 0 gagal. Bantuan presisi: 338/338 dan 477/477.
  Kontrak sumber UI 100/100, parser 7/7, contoh piksel 2/2. Uji tanda
  tangan 6/6 memakai kunci sintetis; bukan bukti kunci pemilik.
- [Pengujian terstruktur](qa-rc91/check.py) memeriksa 2.296 masukan unik
  dari [data sintetis](qa-rc91/cases.jsonl). Java hanya menerima pertanyaan,
  tidak menerima kunci. Keluaran dinilai dengan aturan terpisah dan
  dicocokkan dengan SHA-256 seluruh panel RC9.1. Uji berikutnya memakai
  10.000 variasi teks pada empat utas; bukan 10.000 pertanyaan baru.

| Lingkup pada kumpulan yang sama | RC8 | RC9.1 |
| --- | ---: | ---: |
| Pasangan dengan dua jawaban tepat | 1.000/1.100 | 1.100/1.100 |
| Klarifikasi | 87/96 | 96/96 |
| Masukan individual | 2.154/2.296 | 2.296/2.296 |
| Bagian terakhir, khusus saran menu | 13/25 pasangan | 25/25 pasangan |

Sebagian besar merupakan regresi. Hanya 25 pasangan terakhir (kelompok
`post`) dibuat setelah APK dibekukan. Angka ini bagian dari total, bukan
tambahan. Rubrik draf menguji bentuk dan kata kunci, bukan semua kebenaran
fakta. Nilai RC8 berasal dari pengujian pembanding, bukan target CI.
Ini bukan akurasi Qwen, skor aplikasi secara keseluruhan atau hasil pengguna nyata.

## Bukti APK uji 2 Januari 2027, terpisah dari pengujian kode

- SHA-256 APK uji ARM64: `690dcc6d96c66f7b2997b331e5f1ab7501d951b016c9769f6ad393f2a9de4fb0`.
  Berkas ini ditandatangani dengan kunci uji. APK, aset Qwen dan kunci
  tidak disertakan dalam Git. Build debug CI tidak menyertakan model.
- Hasil 2.296 panel pada Java, DEX terjemahan dan DEX di Android Runtime
  identik. SHA-256 keluaran Eval8 (Base64 per baris, LF):
  `f942c4368dd85f203fd74ced7f7dcae3acdff5dcbf62e4b4437918e24ccb93b4`.
- Emulator Android 11 x86_64 dengan penerjemah ARM64, tanpa jaringan:
  14/14 skenario, 53/53 pemeriksaan, termasuk data dua toko, penguncian
  ulang, pembatalan edit dan draf. Drive hanya memakai tautan dummy.
  Sesi awal terputus sebelum konfirmasi instalasi. Paket terverifikasi
  setelah emulator dinyalakan ulang; ini bukan bukti instalasi bersih.
- Belum lulus gerbang rilis: instalasi, pembaruan, pemulihan dan penggunaan
  dua jam di HP ARM64 fisik, penilaian kemampuan generatif, tanda tangan
  pemilik serta persetujuan akhir.
