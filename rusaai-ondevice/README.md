# RusaAi On-Device (AI lokal di chipset HP)

APK Android arm64 yang menjalankan model bahasa kecil sepenuhnya di HP:
Qwen2.5-0.5B-Instruct q8 (`.task`, 546.660.344 byte, lisensi Apache-2.0)
lewat MediaPipe LLM Inference 0.10.29. Tanpa server, tanpa API key.

- Model diunduh sekali saat pertama jalan dari Hugging Face resmi
  `litert-community/Qwen2.5-0.5B-Instruct`, diverifikasi SHA256
  `e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2`,
  sesudah itu inferensi 100% on-device (mode pesawat tetap jalan).
- UI chat sederhana, menampilkan waktu token pertama, perkiraan tok/dtk,
  dan RAM aplikasi.
- Syarat: Android 8+ (API 26), CPU arm64, ruang kosong ±700 MB, RAM bebas
  disarankan ≥1,5 GB saat model dimuat.

## Install (3 langkah)
1. Unduh `RusaAi-OnDevice-1.3.apk`, ketuk file-nya, izinkan install dari
   sumber ini bila diminta Android.
2. Buka aplikasi dengan Wi-Fi menyala; tunggu unduhan model 546 MB +
   verifikasi checksum selesai (sekali saja).
3. Status berubah "Siap" → ketik pertanyaan → Kirim. Jawaban dihasilkan
   di chipset HP; matikan internet untuk membuktikan.

## Ambang PASS uji HP
- Jawaban pertama muncul tanpa internet sesudah model terunduh.
- Baris `[on-device · token pertama … tok/dtk … RAM app …]` tampil.
- Catat tok/dtk + RAM + model HP untuk laporan.

## Build
Gradle daemon tidak jalan di VM build (socket daemon terinterupsi), jadi
APK dirakit manual: `manual/build-manual.sh` (javac + d8 + aapt2 +
zipalign + apksigner, SDK resmi dl.google.com, AAR resmi Maven Google).
Proyek Gradle (`settings.gradle.kts` dll.) disertakan untuk build normal
di Android Studio/Gradle ≥8.9. `gradle.properties`/`local.properties`
lokal tidak disertakan (berisi proxy/path mesin build).

## Perbaikan 1.1 (gagal install 1.0)
Penyebab: rakit manual 1.0 mengompresi `resources.arsc` (dilarang untuk
targetSdk ≥30, INSTALL_FAILED) dan native lib terkompresi tanpa
`extractNativeLibs`. 1.1: arsc + .so disimpan tanpa kompresi, sejajar
16 KB (`zipalign -P 16`), `extractNativeLibs=false`, deklarasi
uses-native-library OpenCL dari AAR MediaPipe ditambahkan.

## Perbaikan 1.2 (ikon + sertifikat)
Ikon rusa adaptive (vektor) + legacy PNG mipmap, versionCode 3 /
1.2-ondevice, sertifikat sideload CN=RusaAi. Ganti sertifikat berarti
uninstall versi lama dulu bila sudah terinstall sebelum install 1.2.

## Perbaikan 1.3 (ikon premium)
Ikon rusa premium baru (kepala rusa garis emas + titik cyan di latar teal
#003845) sebagai adaptive icon + legacy PNG mipmap semua densitas,
versionCode 4 / 1.3-ondevice. Sertifikat sama dengan 1.2 (CN=RusaAi),
jadi update dari 1.2 tanpa uninstall.

## Perbaikan 1.4 (UI sama dengan web)
UI disamakan dengan RusaAi web: tema gelap token web (#000/#2b2b2b/#333/
#3a3a3a/#c9c9c9/#7db4ff), header ikon rusa premium + "Chat Orchestrator",
chip "Lokal saja · Rp0", kartu status/unduhan model dengan progress bar,
gelembung chat pengguna kanan + jawaban asisten dengan avatar rusa,
composer dua baris membulat (input + baris +/@/chip mode/tombol ↑),
nav bawah Beranda/Worker/Pustaka/Menu. Mesin inferensi, model, dan
checksum tidak berubah. versionCode 5 / 1.4-ondevice, sertifikat sama
CN=RusaAi (update tanpa uninstall), ikon premium 1.3 dipertahankan.
Dua mode (keputusan 25 Des 06:31): tab Mode Lokal / Mode Flow dengan
penanda aktif. Mode Lokal menampilkan profil device (model HP, chipset,
RAM) dan memilih parameter konteks (512/768/1024 token) sesuai RAM;
model tetap Qwen2.5-0.5B q8. Mode Flow = RusaAi server Colab/VPS:
kolom URL backend + cek health, status jujur BELUM TERHUBUNG sampai
endpoint terbukti; kirim nonaktif di Mode Flow.
