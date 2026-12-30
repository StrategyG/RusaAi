# RusaAi 3.56 — APK → VPS A2A / production release gate
30 Desember 2026 WIB. **GO untuk pilot terisolasi; NO-GO untuk rilis publik/production**. Tidak ada APK baru: yang diuji adalah binary 3.56 yang sudah diberikan ke pemilik, versionCode 70, debug signature, SHA-256 `5171ed9587ff338217f7ecce562bb96c435f84d54aaac651265b681866578e70` dari artifact 18234547948, runtime run 52735255327. ZIP `49ef2843c500a505cd100a42b2d3dc82cc3b40f3b4d2249e5b2ca958ddb9ecb6`, 458552511 bytes. Binary APK 576695783 bytes.

## Bukti aktual
| Gate | Hasil | Lingkup |
|---|---|---|
| [Android CI 3.56](https://github.com/StrategyG/RusaAi/actions/runs/52735255440) | 5/5 PASS | Adaptif 152/152, UI source 85/85, Flow 11/11, VPS 10/10, Colab manual 6/6, deterministic+adaptif native 12/12, UI-only matrix 6/6, feature 7/7, lint 0 error/327 warnings |
| [Runtime model 3.56](https://github.com/StrategyG/RusaAi/actions/runs/52735255327) | PASS | APK model asli, inferensi nyata dan feedback; translated ARM64 di Android 15, bukan HP fisik; tidak mengukur kualitas semantik populasi |
| [APK → A2A native final](https://github.com/StrategyG/RusaAi/actions/runs/52775675649) | **8/8 PASS** | Binary persis, UI native, agent card, token masuk UI, antrean default, penolakan zero send, persetujuan sekali, SHA payload, Pusat hasil, restart APK/server dan zero duplicate |
| [VPS A2A regressi dan TLS final](https://github.com/StrategyG/RusaAi/actions/runs/52775675674) | **41/41 server, 10/10 klien, 14/14 TLS PASS** | Actual HTTP role chain, Caddy 2.10.2, TLS CA lokal, peer loopback simulasi VPN, OS-process restart, database/idempotency; tidak ada VM publik |
| [Preflight 3.56](https://github.com/StrategyG/RusaAi/actions/runs/52735255347) | PASS terbatas | executable/pure JVM/fixture; tidak menggantikan asset/signing/HP |
| Model bundel dari APK persis | PASS | Ekstraksi binary dengan SHA APK/ZIP benar: model 546660344 byte; SHA-256 model dan ukuran lulus gate |
| Release assets aktual | **BLOCKED** | `test/run-jvm.sh --verify-assets` exit 1: "BLOCKED: manifest RAG v6 resmi belum ada". Tidak ada file RAG dalam APK. Pencarian nama asset di Library, tree branch aktif dan beberapa cabang on-device/knowledge terkait tidak menemukan manifest/shard v6. Pin independen belum tersedia |
| Owner release signing aktual | **BLOCKED** | `test/verify-signing.sh` tanpa konfigurasi rilis exit 1: "BLOCKED: konfigurasi/signing rilis tidak terverifikasi." Tidak membuat atau meminta kredensial rilis |
 
### APK native yang benar-benar terpasang
- Run 52771378214, artifact 18249459274: 1–4 PASS; harness selector mengabaikan header Profil pada y≈52 (batas sebelumnya y≥65). Perbaikan pada harness, bukan APK.
- Run 52773456838, artifact 18251116726: 1–5 PASS. Remote task completed, hash approved payload sama, tiga role bekerja dan hasil benar; pemeriksaan substring XML mentah gagal. Koreksi harness membaca XML kemudian JSON terdekode, bukan mengabaikan pemeriksaan penyimpanan. Kedua percobaan gagal disimpan sebagai bukti, tidak dihitung lulus.
- Run 52775675649, artifact 18251052731: 8/8 PASS dan test source commit `56f2d2b0db6646541cef2070446d32c8db881053`. Result JSON membuktikan **SendMessage sekali + GetTask sekali**, 1 tugas persist, planner→worker→verifier, Rp70.000, sisa Rp30.000, total 90 menit, QC 2/2. App state `antrean_kerja` VERIFIED, `pustaka` menyimpan hasil lengkap, audit mencatat terkirim/sukses; screenshot Pusat hasil dan recovery selesai. Hasil adalah artefak rencana/biaya, bukan proyek dunia nyata sudah dilaksanakan.
- Bukti TLS terbaru artifact 18250558051. Empat ZIP asli (termasuk dua percobaan gagal) telah diperiksa CRC dan SHA-256. Arsip privat dengan log dua gate release aktual: 1008728 byte, SHA-256 `243a49bc93f30f3b18f107e36ed9dce11f75ddd5252e9638573278c94bc8feaa`.

## Gerbang produksi belum tersedia
1. APK rilis dengan sertifikat pemilik (operator tepercaya menandatangani di lingkungan aman, jangan kirim password/keystore di chat). Uji upgrade dan retensi data.
2. Manifest RAG v6 resmi, delapan shard sesuai schema, laporan Gate0 dan pin SHA-256 independen disetujui. Jangan mengganti aset dengan dummy, jangan melemahkan gate. Core tanpa RAG hanya boleh dengan keputusan scope pemilik dan implementasi deaktivasi teruji.
3. HP fisik ARM64 native yang diisolasi: API 26/30/33/35, offline, install/upgrade, model quality, RAM/baterai/suhu, TalkBack/rotate/Doze/stop/timeouts/16KB dan soak. Emulator native bridge bukan perangkat fisik. Skrip HP `scripts/qc-hp-rusaai353.py` sudah versi 3.56; bukan izin untuk menimpa/menghapus perangkat pribadi.
4. Host Linux owner, domain/TLS valid, peer VPN terautentikasi, systemd saat boot/restart/soak dan test dari HP secara nyata. Tidak menyewa atau mengaktifkan VM berbayar. Colab gratis tetap interaktif, bukan VPS 24 jam. [Panduan server](../vps-a2a/README.md).
5. Pemulihan Drive nyata dengan persetujuan mount manual, endpoint eksternal sah, kualitas model semantik jangka panjang, review dependensi/privasi dan operasi target. Test restart setelah task completed lulus, belum membuktikan UI resume bila transaksi APK putus ketika task masih berjalan. A2A worker saat ini terbatas pekerjaan terstruktur; bukan cloud browser atau arbitrary project execution.
 
**Keputusan akhir:** tidak ada kegagalan tersisa dalam 8/8 skenario native APK→A2A yang diuji; seluruh rilis masih ditahan oleh gerbang nyata di atas. Tidak ada penghapusan persyaratan atau peningkatan label tanpa bukti.
