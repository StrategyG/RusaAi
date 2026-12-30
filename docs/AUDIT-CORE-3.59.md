# Audit kelayakan RusaAi 3.59 Core Deterministic-First — 31 Desember 2026 WIB

## Putusan
**GO untuk pilot terkontrol dengan data sintetis; NO-GO untuk rilis produksi publik.** Seluruh 5 workflow CI pada source commit `3270cf6594c220551dd1aa57871701121d106c45` sukses. Ini membuktikan kelompok uji yang dijalankan, bukan 100% kelayakan operasi. Inventory bukti lapangan dijalankan terhadap APK yang benar dan mengembalikan `NO_GO_EVIDENCE_INCOMPLETE` (exit 2, coverage 0/7). Tidak menggunakan skor audit historis sebagai angka versi ini.

## Identitas binary
- RusaAi 3.59-ondevice-core, versionCode 73, package id.rusaai.ondevice, minSdk 26 / targetSdk 35, ARM64-v8a debug signed v2. Bukan signing produksi pemilik.
- [APK runtime & native A2A](https://github.com/StrategyG/RusaAi/actions/runs/52795163101) 2/2 job PASS. Artifact 18259389375 ZIP 458553801 B; SHA-256 `8e8e219246a5e603064dc3ddebfe7cc98c1b8ab14aaf1f43919f00ae45f40611`.
- Inner APK 576695795 B SHA-256 `1a6a8a3b610b4ade5e208dfd57721d01f2692ba8b00adf997b416d18d6d33020`; unduhan diverifikasi CRC, SHA, size. Model tunggal assets/qwen25-05b-q8.task 546660344 B SHA-256 `e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2`, RAG tidak dibundel (sesuai keputusan scope).
- APK dan screenshot disediakan pribadi kepada pemilik, versi 3.58 Premium tetap stabil.

## Bukti uji
| Kelompok | Hasil | Sifat bukti / batasan |
|---|---|---|
| [Preflight](https://github.com/StrategyG/RusaAi/actions/runs/52795163154) | 322/322 unit test Python, JVM regression seluruhnya, scanner 0 temuan | Kode & boot lokal, bukan deployment atau bukti bebas kerentanan |
| Marketplace JVM | 37/37 + 10.000/10.000 oracle independen | CSV anonim sintetik, formula dan tarif input; tidak ada pajak resmi/publikasi |
| Property | aritmetika 10.000/10.000, margin 10.000/10.000, approval race 100/100 (1.600 attempts) | Uji deterministik; bukan evaluasi model atau transaksi nyata |
| [VPS QC](https://github.com/StrategyG/RusaAi/actions/runs/52795162998) | server 49/49, Java client 10/10, Caddy TLS 17/17 | Role HTTP loopback nyata, worker berhenti 503 tanpa task, local CA dan peer simulasi; bukan live VPS/VPN |
| [Android CI](https://github.com/StrategyG/RusaAi/actions/runs/52795162986) | 5/5 jobs, UI source 94/94, 0 lint error, 331 warning | Kompilasi Android; matrix light/dark 320/360/412 dp 6/6, fitur 7/7, UI emulator |
| Flow, VPS UI, Colab manual | 11/11, 10/10, 6/6 | Synthetic server/browser intent; bukan login atau runtimes Google/Drive/Notion |
| Deterministik & adaptif native | 12/12 | UI-only build; validasi, scaffold, preferensi |
| Actual ARM64 model runtime | install, launch, deterministic 14 & 5, actual model draft, adaptif feedback PASS | Android 15 x86 dengan ARM64 translation, satu output model bukan benchmark semantik |
| Actual @aset native | 7/7 | shortcut, empty CSV, invalid PII tanpa raw prefs, exact angka/ranking (Rp30.700, 34,11%), reject/approve brief, clear invalidasi |
| Actual A2A native | 8/8 | APK persis hash di atas, reject zero send, approval once, role planner→worker→verifier, result, restart, legacy RAG cache unchanged |
| [Legacy regression 3.56](https://github.com/StrategyG/RusaAi/actions/runs/52795163123) | PASS | Kompatibilitas pilot lama, tidak ditambahkan ke angka cakupan 3.59 |
| Evidence inventory | 8/8 fixture PASS; manifest aktual 0/7 | Checksum evidence bukan bukti keaslian/kelayakan; NO-GO field |

### Risiko/review
- P0 hard gates (belum diuji, bukan klaim kerentanan yang ditemukan): HP native ARM64, signing pemilik, cold-start/OEM, soak target, privasi lintas akun, evaluasi semantik dan pilot seller. Tidak boleh dilewati.
- P1 privacy boundary: schema anonim ketat, PII heuristic tambahan dan consent exact diuji; detektor tidak mencakup semua PII atau encoding. Jangan masukkan data customer ke chat/CSV. Akses clipboard eksplisit manual, bukan publish/account write. Test existing optional connectors secara terpisah dengan izin pengguna.
- P1 runtime lint: 331 warnings (191 SetTextI18n, 97 ApplySharedPref, 24 DrawAllocation, 9 DiscouragedApi, 10 lainnya). Tidak ada lint error; synchronous commits sengaja digunakan untuk beberapa persistence safety gates, perlu profiling dan jank/ANR pada perangkat fisik sebelum memperbaiki tanpa melemahkan durability. 24 alokasi draw perlu profil; lokalisasi resource dan ikon minor.
- P1 startup/latency: native bridge bukan performa HP; cold-start OEM, baterai dan storage belum diukur. 1 output model belum membuktikan kebenaran.
- P2 UI panel marketplace dapat discroll; CSV mentah padat, tombol berdekatan. Semua fungsi diuji, perlu usability dengan pengguna nyata. Tidak mengubah UI chat premium.

## Tujuh bukti lapangan wajib
| Gate | Kriteria konkret | Hasil |
|---|---|---|
| Install/upgrade physical | APK release signed, install & upgrade pada HP ARM64 nyata; profil/ingatan/data app aman; model offline | BLOCKED |
| Owner signature | Key pemilik, verifikasi signature/install upgrade; simpan kunci aman dan jangan unggah secret | BLOCKED |
| Cold-start/OEM background | Log minimal 20 cold starts/restarts di perangkat target, proses kill/relaunch; data dan kerja recover, tidak ada crash/duplikat | BLOCKED |
| Soak PC target | 2 jam pada i5 gen-6/8GB tanpa GPU, RSS/CPU/time/error, worker stop + restart, 0 retry tanpa izin; tidak ganti dengan cloud emulator | BLOCKED |
| Privasi & isolasi | Synthetic dua akun pada konektor yang dipilih, negative access, verify consent/revoke dan export anonim; no data pelanggan | BLOCKED |
| Kualitas semantik | Dataset tugas berlabel independen, score/abstention/galat; bukan jaminan zero hallucination | BLOCKED |
| Validasi workflow seller | Satu seller nyata (>=15 SKU anonim), waktu pengerjaan/akurasi/QC manual, validasi nilai/paid engagement; tidak fabrikasi revenue | BLOCKED |

Dot hanya memiliki cloud computer; belum tersambung ke HP fisik dan PC target. Opsional Colab/Drive/VPS/Notion tetap butuh uji authorized live terpisah sebelum diiklankan sebagai produksi. Tidak ada biaya cloud/API atau publikasi otomatis.

## Artifact bukti asli (checksum & CRC diverifikasi)
Runtime + marketplace: 18258189815 `8db86eb9d0a7210c02d015bfaa547bbca22243bd9edd35d86191a8c82c2c3900`; exact A2A: 18259587292 `783fe274a5830426d421996c347fc19e05ea25926891d8541bf702bd794e8619`; UI: 18257819962 `1a4b2bee057fd4b0c0da00d7774f56fbe395305df811041f29a09544f6c883a7`; Flow: 18258698255 `e265980f6375f9ac4d9106bb0e2466f3b441b0acd20ccab6f78dbdc79b1b3d1e`; VPS UI: 18260146787 `38524f895d3d363c168f020a277ce63d6bc08f2b5f2b2c923590581ac89f0af3`; Colab+deterministic/aset: 18259876787 `8e76421ca7ed878a5739498483db795483b02926435d7a35f1e075adb449557f`; lint 18258622974 `aa21fd2cf2bd3f2d5156374862d33788ee2ebeed2e067a2a70beae98910edf3f`; VPS QC 18259711020 `34beed1ddc5e1e37cc3df24468cc611fc21c9c00b09b4124ba56f4be3246ab07`.
