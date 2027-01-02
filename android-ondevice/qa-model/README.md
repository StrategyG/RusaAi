# RusaAi Utama Uji · model opsional

Basis: StrategyG/RusaAi, cabang dot/ondevice-ui-baru, commit 05f5357c2691bc61f80065ecf775470c059a266f.
Ini varian uji terpisah, bukan pembaruan resmi. Jangan hapus instalasi sebelumnya.

## Alur

1. Pasang APK uji `id.rusaai.ondevice.modeltrial01` di Android arm64. Tampilan dan fitur deterministik berjalan tanpa bobot; chat bebas memerlukan Android 9+ dan RAM yang cukup.
2. Buka aplikasi. Pilih **Tanpa model** untuk tetap offline, atau izinkan unduhan otomatis lewat Wi-Fi tidak berkuota. Persetujuan dapat diubah di **Kelola model**. Model awal: Qwen2.5-0.5B-Instruct MediaPipe q8, 546.660.344 byte, bukan bobot hasil pelatihan baru. Sediakan ruang tambahan untuk verifikasi dan cadangan. Model disimpan per aplikasi, tidak dibagi dengan APK lain.
3. Panel depan adalah perancang kerja. **Chat Model** membuka layar native untuk perintah lokal, Pustaka, dan chat dengan inferensi. Chat bebas tidak menghapus draf ketika model belum siap. Asisten tidak mengalihkan chat ke cloud karena model belum ada.
4. Berkas yang lolos verifikasi belum berarti mesin siap. Model dicoba saat permintaan bahasa bebas. LocalEngine membuka mesin dan sesi MediaPipe sebelum menyatakan model dapat dipakai. Masalah versi baru bisa ditangani dengan cadangan yang sebelumnya telah diterima, jika tersedia.

## Batas komponen

- Launcher: UiBaruActivity memuat aset lokal dengan jaringan WebView diblokir. Bridge hanya membuka layar native dan pengaturan model. Distribusi model berjalan melalui Java native, bukan melalui JavaScript.
- Pengaturan & penyimpanan: id.rusaai.models, rekaman versi bertanda tangan, batas ukuran, SHA-256, pemeriksaan kompatibilitas, penyimpanan privat, kandidat dan versi terakhir yang berfungsi.
- Mesin: LocalEngine menginisialisasi MediaPipe dan sesi; MainActivity mempertahankan kendali izin, batas perangkat serta kebijakan perintah lokal.
- Tidak ada unduhan model melalui URL bebas. Jalur aset APK versi lama tetap terpisah. Gerbang rilis pemilik tidak diubah. Bukan izin mengirim chat ke server.

## Reproduksi

Di android-ondevice dengan Android SDK 35 dan Gradle 8.10.2:

    gradle :app:assembleDebug -PrusaaiModelTrial=true
    gradle :app:assembleDebug -PrusaaiModelTrial=true -PrusaaiUiEmulator=true
    bash test/run-jvm.sh
    python3 qa-rc91/check.py

Alternatif di lingkungan uji tanpa instalasi Gradle lengkap: APK dibangun langsung dengan aapt2, javac (Java 17 target), D8, zipalign -P 16, apksigner dan sertifikat **uji**. Dependensi diambil sesuai app/build.gradle.kts. Paket manual memakai manifest aplikasi dan library native MediaPipe, bukan penggabungan manifest Gradle untuk layanan analitik. Tidak ada klaim verifikasi build Gradle atau kesetaraan byte.

    python3 qa-model/check.py APK_UJI PATH_BUILD_TOOLS_35 arm64-v8a
    python3 qa-model/ui.py APK_UJI PATH_CHROMIUM

check.py dikhususkan untuk sertifikat uji manual. ui.py menguji berkas dari APK memakai Chromium dan bridge pengganti, bukan perangkat Android. Uji native: kompilasi FlowCheck.java dan AndroidManifest.xml dalam folder ini sebagai APK instrumentasi API 29+, tanda tangani memakai kunci uji sama, lalu pada emulator bersih jalankan:

    adb install em.apk
    adb install qa.apk
    adb shell am instrument -w id.rusaai.modelcheck/.FlowCheck

Tetap perlu uji HP ARM64, unduh lewat Wi-Fi nyata dari aplikasi, gangguan jaringan, pemulihan versi, inferensi offline, stabilitas dan tanda tangan pemilik sebelum rilis.
