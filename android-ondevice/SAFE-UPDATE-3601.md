# Core 3.60.1: instalasi uji dan pembaruan
Dua jalur berbeda. Tidak satu pun menghapus aplikasi, menyalin data privat
dari aplikasi asal, menonaktifkan verifikasi Android, atau menerbitkan rilis.

* **RusaAi Uji 3.60.1** memakai `id.rusaai.ondevice.trial3601` (debug).
  Pasang di samping pilot lama. Aplikasi uji mulai kosong. Jangan gunakan
  akun asli atau chat penting; login Google bawaan dan Timpa dinonaktifkan.
  Shortcut, provider, callback, dan penyimpanan terpisah. Ekspor lama
  bukan cadangan lengkap. Jangan hapus versi lama untuk mengatasi konflik.
  Tiap runner CI bersifat sementara. Jangan menganggap dua hasil CI dari
  runner berbeda memakai kunci sama, bahkan jika nama file cocok.
* **Rilis pemilik** tetap memakai `id.rusaai.ondevice`. Jangan menggunakan
  kunci debug. Simpan keystore dan pin sertifikat independen hanya di
  lingkungan milik operator, bukan Git, chat, atau artefak CI.

## Perintah lokal di android-ondevice/
```
python3 test/test_upgrade_guard.py
bash test/test-signing-gate.sh
gradle -PrusaaiTrial=candidate :app:assembleDebug
```
Pilot memerlukan aset Qwen dengan hash resmi; lakukan verifikasi
`python3 test/verify-core-apk.py app/build/outputs/apk/debug/app-debug.apk`.
Pasangan seed (74) dan candidate (75) hanya simulasi upgrade pada kunci
uji yang sama. Bukan migrasi data dari 3.59 atau 3.60. Bukti CI memakai
dua pilot asli yang diverifikasi dari arsip GitHub. Bila salah satu arsip
kedaluwarsa, hentikan dan sediakan kembali arsip dengan hash yang sama.

## Sebelum membagikan pembaruan untuk rilis yang sudah ada
Siapkan ANDROID_HOME, SDK Build Tools 35.0.0, JDK 17, Gradle 8.9, Python
3.11+, aset lengkap dan lima variabel signing dari build.gradle.kts.
Tetapkan RUSAAI_PREVIOUS_APK ke path absolut APK rilis sebelumnya dan
RUSAAI_RELEASE_CERT_SHA256 ke pin asli dari catatan pemilik yang tepercaya.
Jalankan `gradle :app:verifyReleaseUpgrade`, bukan sekadar assembleRelease.
Perintah membangun APK rilis kemudian memverifikasi kedua APK, nama paket,
kenaikan versionCode dan sertifikat rilis. Kegagalan menghentikan proses.
Kunci hilang, tanda tangan berbeda, rotasi kunci, APK lama debug atau
identitas tidak terbukti: jangan distribusikan sebagai pembaruan langsung.
Rilis pertama perlu identitas pemilik baru dan rencana migrasi terpisah.
Pasangan kompatibel belum membuktikan data nyata bisa dipulihkan; lakukan
uji pada perangkat fisik khusus, dengan bukti sebelum dan sesudah.
