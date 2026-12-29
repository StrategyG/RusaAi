# RusaAi 3.43 — hardening dan desain bersih

**Status: kandidat pilot. Bukan rilis production.**

Bukti tanggal 29 Des 2026, source commit
`81016214dccec66b0f3a4b9f4b4fff465d17cb72`.
[GitHub Android CI #7](https://github.com/StrategyG/RusaAi/actions/runs/52525120641)
completed/success.

| Gerbang | Bukti |
|---|---|
| JVM | 1687 PASS, 0 FAIL; statistik 45/45 |
| Synthetic signing gate | 5/5 PASS, termasuk pin/alias/password salah dan pin kosong |
| Gradle debug | BUILD SUCCESSFUL, source-only |
| Validasi paket debug CI | apksigner verify; zipalign -P 16; ARM64, target API35 |
| Lint | 0 errors, 324 warnings, turun 17 dari 341; seluruh diagnostic inventory disimpan sebagai artifact CI |
| APK pilot manual dengan Qwen | 579446221 byte; SHA-256 `c9ce0c0c2fa0bfa3a18d70b965583c600a6bdcd7ae4381063f6f76be8ff1b81a`; versionCode 55; v2/v3; zipalign 16KB lulus; model in-APK ukuran/hash lulus |
| Release asset gate | model PASS, BLOCKED manifest RAG v6 resmi belum ada; exit 1 |
| Release signing gate tanpa owner env | BLOCKED; exit 1 sesuai harapan |
| Android ARM64 nyata, screenshot dan inferensi | NOT VERIFIED |

Audit lint residual: 189 SetTextI18n, 93 ApplySharedPref, 24 DrawAllocation,
7 DiscouragedApi, 3 HardcodedText, 2 UnusedAttribute, 2 GradleDependency,
1 Overdraw, 1 ObsoleteSdkInt, 1 MonochromeLauncherIcon, 1 ChromeOsAbiSupport.
Tidak ada baseline atau suppress baru untuk menutupi warning. Locale-root
memperbaiki semua 14 DefaultLocale; data backup diperketat. Warning commit
SharedPreferences perlu ditelaah per transaksi agar durability tidak rusak,
bukan diganti apply() secara massal. Monochrome tersedia via qualifier v33,
lint masih melaporkan 1 karena varian v26. MediaPipe dipertahankan versi
0.10.29 karena kompatibilitas model harus dibuktikan sebelum upgrade.
Arm64-only disengaja.

## Visual 3.43
Chat pertama/lama jadi pusat: toolbar satu baris di atas pesan, quick access
+ / riwayat / sementara, card status teknis di Beranda/Komputer, avatar
dan pengaturan tetap mudah dijangkau. Welcome tanpa CTA cloud, tombol aksi
pesan dalam menu ringkas, kekuatan di composer, navigasi lebih hemat ruang.
Pratinjau visual hanyalah ilustrasi layout; tidak ada screenshot HP asli.

## Device smoke tanpa merusak data
Pada **HP/profil uji terpisah yang sudah berisi APK pilot 3.43 debug**, jalankan:
```sh
adb devices -l
cd android-ondevice
python3 test/device-smoke.py --self-test
python3 test/device-smoke.py --serial SERIAL_UJI --isolated-test-device --out rusaai-device-evidence
```
Parser fixture lulus 5/5; belum dieksekusi pada HP. Script tidak install,
uninstall, clear data, mencoba login, atau mengirim pesan. Ia menolak
rilis non-debug/versi lain, menguji layar awal, akses riwayat dan Sesuaikan,
mengetik marker sintetis di chat sementara, menutup dan memastikan marker
hilang dari tampilan, menangkap screenshot normal saja. Ini subset smoke,
bukan pembuktian privacy-at-rest atau inferensi. Uji fisik selanjutnya
tetap mengikuti checklist PRODUCTION-ACCEPTANCE-3.42.md (berlaku 3.43).

## Release gate tersisa
1. Model dan RAG resmi lengkap, pin manifest asal dipercaya.
2. Penandatanganan pemilik: set lingkungan aman
   `RUSAAI_KEYSTORE`, `RUSAAI_STORE_PASSWORD`, `RUSAAI_KEY_ALIAS`,
   `RUSAAI_KEY_PASSWORD`, `RUSAAI_RELEASE_CERT_SHA256`; sertifikat
   harus cocok dengan APK 3.41 resmi. Tidak mengirim key atau password
   lewat chat, tidak menyimpan ke GitHub.
3. Uji ARM64 nyata API 26–35; layout 320/360/412dp, font/TalkBack,
   light/dark, keyboard, fresh-install/upgrade, cold/warm inference offline,
   memory/durability, temporary draft/auto-lock, alarm/heartbeat, RAM/daya,
   crash/soak, restore/rollback.
4. Review warning dan lisensi dependency; keputusan layanan berbayar/terms
   masih memerlukan pemilik, tidak termasuk pilot APK lokal.
