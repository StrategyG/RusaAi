# RusaAi 3.42 — bukti build pilot revisi 2

Tanggal verifikasi: 29 Desember 2026. **Status: PILOT, belum ready production.**

## Cakupan
- Branch: `dot/ondevice-production-3.42`, implementasi Android berbasis 3.41.
- Source commit yang diuji: `10797d286fae590f871a86273bcccab4d665044b`.
- [GitHub Actions Android CI #5](https://github.com/StrategyG/RusaAi/actions/runs/52521037280): completed, success.
- Build Gradle `:app:assembleDebug` dari sumber (tanpa RAG/model/signing rilis) sukses; `:app:lintDebug` sukses.
- JVM: HASIL: 1656 PASS, 0 FAIL; SEMUA UJI LULUS 45/45.
- Lint: 0 errors, 341 warnings. 16 error run sebelumnya diselesaikan: guard API biometrik dan konstanta izin Android. Warnings bukan bukti semua risiko telah selesai.
- Revisi 2 juga memanggil pembatalan native MediaPipe ketika pengguna menghentikan/menukar chat; efek pada perangkat belum diuji.

## APK pilot (build manual, dari sumber Java yang sama)
- File: RusaAi-3.42-Pilot-r2.apk; versionCode 54, versionName 3.42-ondevice.
- 579429384 byte; SHA-256 `f92f624d2710b41a3e1da332ee06dca4f1037875afaec451f3607805e06dd98e`.
- Android SDK 35, minSdk 26, arm64-v8a, debuggable; javac 17, aapt2, d8, MediaPipe 0.10.29.
- apksigner v2/v3 lulus; zipalign -P 16 lulus. Sertifikat uji bukan sertifikat 3.41, jadi jangan uninstall aplikasi lama untuk memasang pilot.
- Model bundel 546660344 byte; hash SHA-256 `e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2` cocok dalam APK dan tidak dikompresi.
- RAG resmi tidak tersedia. Gerbang produksi fail-closed (exit 1: manifest RAG v6 resmi belum ada). Kunci rilis pemilik tidak tersedia dan tidak diminta lewat chat.

## Masih harus dilakukan
1. Pasang manifest/pin dan semua shard RAG v6 resmi di lingkungan rilis terotorisasi (bukan placeholder).
2. Gunakan penandatanganan rilis asli di lingkungan pemilik. Tidak menyimpan kredensial atau key di repo.
3. Uji HP ARM64 nyata: fresh install + upgrade 3.41, layar/IME/TalkBack, model offline, privasi chat sementara, cancel dan pending request, telemetry lokal, heartbeat/notification, RAM/baterai/soak, rollback.
4. Tinjau 341 warning lint secara terarah dan selesaikan risiko sebelum publikasi; cek kebenaran jawaban model aktual.

Pratinjau visual berupa ilustrasi dari layout, bukan screenshot perangkat atau bukti inferensi. Build CI hijau tidak berarti perangkat telah diuji atau produk siap rilis.
