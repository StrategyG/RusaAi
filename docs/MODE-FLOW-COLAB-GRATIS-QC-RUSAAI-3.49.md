# QC RusaAi 3.49 – Colab gratis interaktif (29 Desember 2026)

Keputusan pemilik: Colab gratis interaktif, tanpa VM atau VPS berbayar. Google login dan Run dilakukan sendiri pada situs resmi. Tidak ada tunnel, login otomatis, heartbeat atau pemantauan runtime Colab gratis, eksekusi latar belakang, atau pembayaran. APK lokal tetap utama; Flow VPS opsional hanya untuk worker milik pengguna yang diizinkan.

## Bukti notebook
Notebook [RusaAi_Gratis_Interaktif.ipynb](../colab/RusaAi_Gratis_Interaktif.ipynb), [QC nyata](../colab/README.md). Model Qwen resmi GGUF, SHA256 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db, runtime llama-cpp-python 0.3.18 dikompilasi dari sumber. Sel aktual dieksekusi lokal: 2+3 menghasilkan 5, 4+3 menghasilkan 7, pesan kosong tidak dijalankan, input di atas batas ditolak, cleanup lulus. Bukan bukti login atau runtime Google live.

## Pemeriksaan APK
Source aplikasi: f57fc6227fd781c2badb5f693b7ad243df73418d (CI #27).
Commit QA akhir: d819c8b980a0339c83900968d8832dcfc7aa07c0 (perubahan **hanya** test harness untuk overlay clipboard, source aplikasi sama).
[CI #28](https://github.com/StrategyG/RusaAi/actions/runs/52566217318): **5/5 job sukses**.
- Colab manual native 4/4: login/Run manual tanpa browser launch; pratinjau exact dan penolakan menjaga draf; copy tidak mengirim; hasil ditempel disimpan lokal dan berlabel belum diverifikasi.
- VPS Flow 8/8 (fixture), legacy Flow 8/8 (fixture).
- Native UI matrix 6/6; existing feature smoke 7/7.
- JVM 1687 PASS, 0 FAIL. Follow-up 47/47; HTTP transport 56/56; UI source 54/54; signing gate 5/5.
- Gradle source debug build berhasil; lint 0 error, 328 warning.
CI #27 Colab 3/4 karena overlay clipboard Android menutupi tap; setelah menguji ulang dengan waktu tunggu/retry UI yang benar, CI #28 4/4 lulus. Tidak ada bypass assertion.

## APK pilot ARM64 yang diserahkan
Artefak source-only CI #27 ID 18161918808, ZIP SHA256 a0b94756eb9d4b6a4a9eb6a153b0b3827541518dbf8c0f2befed93794baf99dc.
Repack dengan model .task asli 546660344 byte SHA256 e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2.
APK 3.49-ondevice versionCode 63, ARM64, minSdk 26, target 35, debug, 576425856 byte.
SHA256 APK 72c80c5b16e48126b0372bf423dff5bfad5599190792a9ecd54bbc9e123a0afe.
SHA256 ZIP 5513e68622e37e7fa401b061ce02a471b255eec987c1d883c8c1ebfc89d5bb65 (458688313 byte).
Apksigner v2/v3, zipalign 16KB, ZIP integrity, ukuran/hash model lulus. Kunci pilot baru; jangan pasang sebagai upgrade instalasi release. Bukan APK release.

## Status
100% lulus untuk suite yang dijalankan, bukan sertifikasi production atau kesetaraan seluruh Dot.
Belum diverifikasi: runtime Colab live, Android ARM64 fisik dan inference .task, RAG resmi v6 dengan pin, signing release, migrasi/upgrade dan ketahanan baterai. Tidak ada provisioning VM, deployment server, Google login, atau biaya. User dapat menjalankan notebook dan uji pilot sendiri. Worker VPS yang diuji tetap branch kandidat, tidak dideploy.
