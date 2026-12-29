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
