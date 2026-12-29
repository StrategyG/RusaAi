# QC biner dan runtime APK pilot RusaAi 3.49 (30 Desember 2026 WIB)

## Biner persis yang diserahkan kepada pemilik
File Library RusaAi-3.49-pilot.zip, versi 0, 458688313 byte.
ZIP SHA256 5513e68622e37e7fa401b061ce02a471b255eec987c1d883c8c1ebfc89d5bb65.
APK 576425856 byte, SHA256 72c80c5b16e48126b0372bf423dff5bfad5599190792a9ecd54bbc9e123a0afe.
File di-download kembali melalui akses Library resmi. Kedua digest cocok dengan laporan penyerahan.

Pemeriksaan paket aktual:
- ZIP extraction dan CRC semua 53 entri, tidak ada nama duplikat: PASS.
- Apksigner v2/v3, satu signer RSA-2048, pilot certificate SHA256 8f4f2981cf370b30ca44824fad7f19d8203dd9a97415da1ffd406652cde6ae4f: PASS. Debug, bukan release.
- Zipalign -P 16 -c 4: PASS; ELF libllm_inference_engine_jni.so AArch64 dengan PT_LOAD alignment minimum 16384.
- Tiga DEX header SHA-1, Adler-32 dan ukuran valid: classes.dex 4987072; classes2.dex 4928; classes3.dex 1272028.
- aapt package id.rusaai.ondevice, versionCode 63, versionName 3.49-ondevice, minSdk 26, targetSdk 35, ABI arm64-v8a, MainActivity launcher.
- Manifest allowBackup=false dan cleartext eksternal ditolak. Konfigurasi cleartext hanya localhost/127.0.0.1 untuk test dan sambungan lokal.
- Model terbundel 546660344 byte, stored tanpa kompresi, SHA256 e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2: PASS (cocok publisher LiteRT).
- Bandingkan source APK CI #27 (artifact 18161918808) dengan file yang benar-benar dikirim: **49/49 entri non-model byte-identik**. Perbedaan hanya model yang ditambahkan dan blok penandatanganan. Bukti hash tiap entri ada di .github/scripts/pilot349-entry-sha256.json.

## Runtime test sungguhan
Komputer cloud lokal x86_64 tidak memiliki /dev/kvm. Emulator official Android 11 software TCG dipersiapkan, tetapi ADB tidak mencapai boot dalam 240 detik; proses dihentikan. Ini bukan kegagalan install APK karena belum mencapai perangkat.

GitHub Actions dedicated menggunakan source artifact yang sama, mencocokkan 49 entri dengan APK yang dikirim, mengunduh model publisher yang SHA256-nya identik, repack dan tanda tangan fixture terpisah. APK ekuivalen isi (bukan file signature pilot yang sama). Tidak mengunggah APK pribadi asli ke CI.

1. [Android 11 translated ARM64 #1](https://github.com/StrategyG/RusaAi/actions/runs/52576448475):
   Android boot, ABI arm64-v8a, install version 63, launch & composer, ekstraksi model size exact: PASS.
   Model load dan session config terbukti di logcat, XNNPACK weight cache dibangun. Kernel emulator native bridge x86_64 SIGABRT di libndk_translation.so, Arm64WriteToFpcr(unsigned long), CHECK failed: 524288 == 0. App dihentikan paksa oleh OS. Inference FAIL untuk lingkungan ini, tidak membuktikan crash fisik ARM64.
2. [Android 15 translated ARM64 #2](https://github.com/StrategyG/RusaAi/actions/runs/52577911902): workflow sukses.
   - ANDROID BOOT PASS; 15, ABI x86_64,arm64-v8a, bridge libndk_translation.so.
   - APK INSTALL PASS versionCode 63, ARM64.
   - APK LAUNCH PASS; chat composer rendered.
   - Model terbundel diekstrak ke penyimpanan privat app, size 546660344.
   - Wi-Fi dan data dimatikan di emulator test. Prompt sintetis "Tulis satu kalimat tentang rusa di hutan." dikirim dalam Mode Lokal, bukan Flow.
   - UI menunjukkan jawaban nyata dan meta "Dijawab di HP ini · memakai 0 ingatan · 97.7 dtk".
   - ACTUAL LOCAL INFERENCE PASS: non-empty response via model path.
   - COMPLETE: equivalent ARM64 APK runtime smoke on translated emulator.
   Output model (sintetis): "Rusa terkenal dengan kekuatan dan beratnya yang membuat mereka menjadi pemandangan yang indah di hutan. Mereka terdiri dari banyak jenis, termasuk rusa kaki tinggi, rusa tumpuk, dan rusa berat. Jika Anda tertarik untuk melihat rusa, Anda bisa mencari tempat yang indah di hutan atau mencari rasa mereka di tempat-tempat tertentu."
   Ini membuktikan generasi model terjadi, bukan kualitas fakta/instruksi: respons lebih panjang dari satu kalimat dan isinya perlu verifikasi. 97.7 detik pada emulator dengan translasi bukan estimasi waktu HP asli.

## Status
Paket asli yang dikirim lolos integritas; APK ekuivalen ARM64, Android 15 dengan native bridge, lolos uji install/launch/ekstraksi/inferensi. Android 11 emulator mengalami abort translator. Notebook Colab live juga [7/7 PASS](QC-COLAB-LIVE-RUSAAI-3.49.md).
Tidak ada klaim HP fisik diuji, production ready, atau kompatibilitas semua perangkat. Uji ARM64 asli, performa, migrasi, daya, aksesibilitas, serta RAG resmi dan signing release masih wajib. Tidak ada biaya VPS/Colab berbayar dibuat.
