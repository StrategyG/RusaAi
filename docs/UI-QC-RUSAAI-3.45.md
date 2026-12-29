# RusaAi 3.45 • QC visual dan perangkat

Perubahan terhadap 3.44 berdasarkan audit pratinjau:
- ikon pengaturan berbentuk cog tertutup, bukan simbol matahari;
- ikon sementara berbentuk bubble chat terputus, bukan tanda minus;
- judul ganda Profil kebutuhan dibersihkan (baris Profil aktif), panduan lebih awam;
- avatar pengganti berbentuk rusa warna natural, aset vektor asli RusaAi yang
  benar-benar dibundel. Gambar referensi asli belum tersedia, ditandai jelas
  pada pengaturan/profil. Jika gambar asli tersedia di kemudian hari, jalur
  gambar tetap dipakai; pilihan vektor pengguna tetap dihormati;
- input multiline membungkus teks. Tidak ada perubahan gerbang keamanan.

## QC dan bukti
1. Jalankan `python3 test/ui-contract344.py` (45 kontrak source/resource).
2. Jalankan `python3 test/device-smoke.py --self-test` (7 fixture parser).
3. Jalankan `bash test/run-jvm.sh` dan `bash test/test-signing-gate.sh`.
4. CI membangun APK ARM64 debug source-only, memvalidasi paket dan lint.
5. Job UI emulator terpisah mencoba menjalankan **APK UI-only x86_64** tanpa
   model, hanya di runner sekali pakai. Width 320/360/412 dp x 2 tema.
   Ia mencatat screenshot native, hierarki aksesibilitas, touch target 48dp,
   send kosong disabled, wizard lewati, draf sementara, Sesuaikan dan Back,
   riwayat. Bila emulator/KVM tidak tersedia, job gagal dengan status
   BLOCKED; tidak boleh memasukkan uji yang tidak dijalankan dalam skor lulus.
6. Gate UI 20 poin dari `UI-ACCEPTANCE-RUSAAI-3.44.md` tetap berlaku.
   Emulator UI tidak mengganti uji inferensi Qwen, RAM/baterai, TalkBack/font,
   ARM64 fisik atau kesamaan visual dengan referensi Dot asli.
7. Mode Gradle `-PrusaaiUiEmulator=true` mengubah ABI hanya untuk pengujian
   dan menonaktifkan varian release. Build biasa tetap ARM64, versionCode 57.

Tidak ada klaim 100% visual atau production readiness sampai seluruh gate
yang relevan lulus dengan bukti nyata.

## Bukti 3.45 dan perbaikan native 3.45.1

- Source 3.45 `352242568e06e4b1b0dd56c29e617cf122db361c`.
- [CI #11](https://github.com/StrategyG/RusaAi/actions/runs/52539583130):
  job ARM64 sukses (JVM 1687, statistik 45, kontrak UI 45, parser 7,
  signing sintetis 5, 0 lint error/324 warning). Native job gagal boot
  karena AVD tidak ditemukan; ini bukan pass.
- APK pilot 3.45 tervalidasi v2/v3 dan zipalign 16KB; model hash cocok.
  Ukuran 576401081 byte, SHA256 `4d3b86e9bf60d220978674ad29c253e0ad363b145763e5c75ecb56a662e00c64`.
  Pilot telah dikirim; key uji baru, tidak untuk upgrade aplikasi resmi.
- [CI #12](https://github.com/StrategyG/RusaAi/actions/runs/52540841195):
  AVD path diperbaiki. Emulator Android benar-benar boot, install aplikasi
  x86_64 UI-only berhasil. Pemeriksaan native 320dp gagal karena target
  sentuh pemilih Kekuatan di bawah 48dp. Uji ini **gagal**, bukan 100%.
- 3.45.1 (versionCode 58) memberi chip Kekuatan tinggi eksplisit 48dp dan
  lebar/tinggi minimum. Test berikutnya merekam ukuran target dp dan screenshot
  chat kosong sebelum pengecekan agar kegagalan mudah didiagnosis.

## Native Android 3.45.1 lulus matriks, audit visual lanjutan
- [CI #13](https://github.com/StrategyG/RusaAi/actions/runs/52541573449),
  source `82ec5b441bc29c402188f4fadd8e054ca3c9962a`, job ARM64 dan UI emulator
  completed/success. 46/46 source, parser 7/7, JVM 1687, statistik 45/45,
  signing 5/5, lint 0 error/324 warning.
- 6/6 native UI smoke Android 35 x86_64, 320/360/412dp x terang/gelap.
  Area Kekuatan masing-masing 116/156/208 × 48dp. Screenshot native
  asli artifact 18153592921, digest
  `ca9e983e24ce523f7c6254504e9c1d685830993c4caed423ca2778067fd7b69c`.
- APK pilot 3.45.1 576401081 byte, SHA-256
  `6d42aaf35af4632d7faca691e353cd80029c2149ef51cd76b307ee1563b164f0`.
- Pemeriksaan visual screenshot menemukan ikon mikrofon kosong, walau label
  dan target sentuh 48dp lolos. Karena itu skor visual penuh belum sah.
- 3.45.2 (versionCode 59): mikrofon menjadi ImageButton Android dengan
  vektor dan tint native. Gate screenshot baru mengukur piksel kontras
  ikon pada area mikrofon asli; fixture memastikan area kosong ditolak.

## Hasil final 3.45.2 — 29 Desember 2026
Source commit `7e741f9fb3c604e8274911365e4d6bca84aeced9`.
[CI #14](https://github.com/StrategyG/RusaAi/actions/runs/52543219933)
job ARM64 source-debug dan Android UI-only emulator sukses.
- JVM 1687/1687, statistik 45/45, signing gate sintetis 5/5.
- Kontrak source/resource UI 47/47, fixture parser 7/7,
  fixture piksel 2/2, lint 0 error/324 warning.
- Native emulator Android 35 x86_64: 6/6 ukuran 320/360/412dp masing-masing
  terang/gelap. Target pemilih Kekuatan 116/156/208 × 48dp; target sentuh
  lainnya lulus. Chat sementara, draf dihapus, riwayat, Back dan Sesuaikan lulus.
- Ikon mikrofon: 132/576 piksel kontras pada area pusat target di keenam
  konfigurasi (versi 3.45.1 0/576). Screenshot asli diperiksa; ikon tampak.
- Artifact screenshot/hierarki/log UI 18154526600, ZIP SHA256
  `9c12dc66808dc1eaf27591d3b2ec18a2147ed3470dd7a08f46aa3a6704b0d502`.
- Paket pilot ARM64 ber-Qwen lokal diturunkan dari artifact CI #14
  18152623622 (digest `ee382b6193014b71035ef142c475787177098ec7fae79cd6bf3ac05e66628334`),
  model hash cocok, zipalign 16 KB dan penandatanganan uji v2/v3 lulus.
  APK 576401081 byte, SHA256
  `60b49b38091e24db61a782ce05f53747a35485bdcc242bf91596e02b3945ab6d`.
  Key uji sama dengan pilot 3.45/3.45.1 di sesi ini, bukan key produksi.

**100% PASS hanya untuk suite yang dieksekusi.** Gate 20 poin penuh masih
memerlukan referensi UI Dot asli, perangkat ARM64, font scale/TalkBack, uji
inferensi, suara, upgrade, performa, baterai, data at rest dan gerbang release
RAG/signing pemilik. Tidak ada klaim pixel-identik atau production-ready.
