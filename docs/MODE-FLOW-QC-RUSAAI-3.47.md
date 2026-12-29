# Mode Flow 3.47 — penguatan dan QC

Baseline Android RusaAi 3.46, model lokal Qwen tetap sama. Mode Flow
adalah tambahan opt-in pengguna; bukan Google Flow, bukan komputer selalu
aktif, tidak membuat akun atau layanan cloud baru.

## Temuan dan koreksi
1. Token lama sebelumnya dapat terpakai ketika alamat server berubah.
   Sekarang server dipilih melalui konfirmasi alamat eksplisit, canonical
   origin HTTPS tanpa path/query/fragment/kredensial (HTTP hanya loopback).
   Kunci terenkripsi terikat origin. Token lama tanpa bukti ikatan tidak
   digunakan; pengguna perlu pairing ulang. Ganti alamat mencabut kunci
   lokal, kode dan pending token.
2. Tombol putus dahulu hanya menghapus kode dan status. Sekarang token aktif
   dan pending serta metadata ikatannya dihapus, epoch sambungan berubah,
   hasil operasi lama diabaikan. Ini **pemutusan lokal**, bukan revokasi
   server atau pemadaman notebook. Tombol Putuskan Flow tersedia langsung.
3. Respons status lama tidak boleh mengaktifkan token pending. Kode 6 digit
   berlaku 1–600 detik, token pending disimpan terenkripsi, promosi token
   hanya sesudah status HTTP 200 ONLINE dengan token pending itu sendiri.
   Health tidak mengirim token; health sukses bukan bukti Colab siap.
4. Redirect HTTP ditolak, body/request maksimum 1 MB, koneksi ditutup,
   timeout dibatasi, status/response diikat origin dan epoch. Health GET
   boleh diulang maksimal 3, POST chat tidak pernah otomatis diulang pada
   503 atau timeout, sebab permintaan mungkin sudah sampai.
5. Persetujuan kiriman menampilkan origin yang sebenarnya dan isi persis.
   Mode berganti, lock, pause, chat sementara, Kill Switch, kontrak tolak
   atau koneksi berubah membatalkan request yang belum terkirim dan hasil
   yang basi; pemrosesan di server yang sudah menerima tidak dapat ditarik.
6. Alamat notebook dari respons dibatasi situs HTTPS Colab resmi dan
   pembukaan melalui konfirmasi. Kode pairing tidak lagi otomatis disalin.
7. Proyek keluar disaring Privat dan field dibatasi, preview JSON persis;
   proyek remote baru diperlakukan sebagai data, disimpan Privat, tidak
   menimpa proyek lokal (termasuk data Privat). Tidak ada kirim ulang otomatis.
8. Mode Flow lebih mudah ditemukan dari menu + Chat. Detail alamat harus
   disimpan eksplisit. Membuka Flow tanpa ikatan tidak melakukan status
   ke server lama/default otomatis. Mode Lokal tetap default.

## Uji
- `bash test/run-jvm.sh`: regresi, statistik, tindak lanjut, dan
  `FlowTransport347Test`: HTTP nyata ke server fixture loopback termasuk
  validasi origin, auth, health tanpa token, kode, status, 401/no token,
  redirect, response/payload limit, POST 503 satu kali, cancel, proyek Privat.
- CI Android: build ARM64 source-only, lint, signing synthetic, smoke UI
  emulator Android 35 x86_64 6 konfigurasi; fitur 3.46 tetap diuji.
- `flow_fixture347.py` berjalan **hanya di runner disposable** pada 127.0.0.1,
  `adb reverse` ke 127.0.0.1 emulator. `flow-smoke347.py` menguji alamat
  eksplisit, pairing, autentikasi pending, preview isi/tujuan dan reject,
  pengiriman satu kali/reply, 503/fallback draft, kembali lokal, putus
  lokal. Seluruh data dan token fixture sintetis, tanpa akun/pengguna asli.
- Mode Flow Android dan `webapp/flow.py` Python lama adalah jalur berbeda.
  Server Android yang relevan ditemukan di branch deploy/mode-flow-control-plane
  (commit 4b4a4c17b8016d04a8cccae47999d5ba72aa7148, subdirektori mode-flow-control-plane, versi 1.10).
  Kontrak diuji lokal dengan kode ini; status deploy live belum dibuktikan. Tidak melakukan probe ke endpoint default, masuk
  ke akun Google, mengeksekusi notebook, membuka tunnel, atau menambah biaya.

## Gate live yang tersisa
Pengguna perlu memberikan akses notebook/control plane yang memang
diizinkan dan perangkat ARM64 untuk menguji pasangan kode, token,
LIVE ONLINE, jawaban nyata, koneksi tidur, revokasi server terpisah,
dan privasi dari Mode Lokal. Jangan mengirim token atau kode pairing
melalui chat. Jangan klaim full Dot parity atau production-ready dari
hasil fixture dan emulator.


## Kompatibilitas control plane riil 1.10 dan kandidat 1.10.1

- Uji server lokal nyata 23/23 terhadap branch deploy versi 1.10 dan
  23/23 terhadap review candidate 1.10.1. Worker adalah fixture loopback,
  bukan Colab nyata. Pair awal menerbitkan token, pair ulang **tidak
  mengembalikan token**. Kode 300 detik. Token yang telah terikat origin
  disimpan saat enrollment agar kedaluwarsa kode tidak mengunci perangkat;
  status ONLINE tetap hanya dari respons autentik. Token lama sebelum
  skema ikatan hanya dapat dipulihkan melalui konfirmasi tujuan eksplisit.
- Chat mematuhi batas 16.000 karakter dan payload server; status disegarkan
  saat Flow aktif, bukti ONLINE kedaluwarsa 30 detik; health tanpa token.
- Proyek return 1.10 hanya memiliki nama/catatan. Id lokal baru dibuat
  deterministik, proyek lama tidak ditimpa, proyek baru Privat bawaan.
- Uji negatif synthetic mengonfirmasi server 1.10 mengikuti worker redirect
  dan meneruskan header rahasia worker ke target redirect. Diperbaiki di
  **branch review terpisah** [dot/flow-control-plane-hardening-3.47](https://github.com/StrategyG/RusaAi/tree/dot/flow-control-plane-hardening-3.47)
  commit 30a2402675c231b64a42a36958a9d29344d9eaad. Guard lokal 2/2 lulus;
  kontrak 23/23 tetap lulus. Tidak ada perubahan branch deploy atau layanan
  produksi.
- Server hanya mengikat satu perangkat. Setelah putus lokal, reset ikatan
  server merupakan tindakan pemilik terpisah. Jangan minta/berbagi
  reset secret, token, atau kode di chat. Deployment 1.10.1 perlu
  peninjauan serta approval pemilik. Jangan membuka server yang belum
  terikat ke publik tanpa kontrol enrollment pemilik.
