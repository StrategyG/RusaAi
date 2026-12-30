# RusaAi 3.60 Core — audit QC kandidat production hardening

31 Des 2026 WIB. Source commit `824abc99ec309c680ad04db6fa62c3e7a9c4ba17` tree `10f92021e45626cd3cdee468fdfb3e356f13676e`. Branch baseline 3.59 tidak ditimpa. Keputusan **GO pilot terkontrol / NO-GO rilis publik**. Semua 5 workflow CI selesai sukses. Tidak ada klaim 100% production readiness karena tujuh gerbang lapangan masih tidak terbukti.

## Verifikasi binary dan bukti
- APK 3.60-ondevice-core versionCode 74, package id.rusaai.ondevice, ARM64-v8a. Debug signed; bukan owner release signature. [Runtime exact APK](https://github.com/StrategyG/RusaAi/actions/runs/52799685971) 2/2 jobs PASS.
- CI artifact 18262032440 ZIP 458554544 B SHA-256 `d6047e76baaf5e53d7e84171be4261969fd805d1cde4f99c7b48e36334a1d1c8` dan inner APK 576695795 B SHA-256 `2fe99914ddd8930a4fce4543e5ab9953df283452c6a1849f0c8d190107f09320`. Download checksum dan CRC diverifikasi, berkas APK sama dengan pengujian actual native.
- Satu model `assets/qwen25-05b-q8.task` 546660344 B SHA-256 `e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2`; exact hash diverifikasi langsung dari APK. RAG tidak ada sebagai aset dan nonaktif sesuai scope.

## Matriks pengujian
| Suite | Hasil | Batasan |
|---|---|---|
| [Preflight](https://github.com/StrategyG/RusaAi/actions/runs/52799686125) | 322/322 tests, JVM regression, Privasi360 20/20, Marketplace359 37/37+10.000/10.000 arithmetic cases, property arithmetic/margin 20.000/20.000, approval race 100/100, inventory 8/8 | Fixture dan runtime kode, bukan uji lapangan |
| Field QC kit | Phone parser 12/12, short actual localhost soak PASS; mode target menolak cloud host Xeon VM | Bukan HP fisik atau target i5gen6/8GB; perlu operator |
| [Android CI](https://github.com/StrategyG/RusaAi/actions/runs/52799685904) | 5/5 jobs, UI source 97/97, visual matrix 6/6, feature 7/7, 0 lint error/334 warning | UI-only emulator; lokalisasi, synchronous persistence dan draw allocation perlu profiling perangkat fisik |
| Flow/VPS/Colab manual, deterministic/adaptive | 11/11, 10/10, 6/6, 12/12 | Fixture/synthetic localhost atau browser intent offline, bukan login Google/cloud live |
| [VPS QC](https://github.com/StrategyG/RusaAi/actions/runs/52799685865) | server 49/49, exact Java client 10/10, TLS 17/17 | Actual loopback dengan worker stop → 503/no new row, local CA/peer simulasi, bukan live deployment |
| Exact APK runtime + marketplace | Actual ordinary on-device model draft, arithmetic & feedback; marketplace native 7/7 | Android15 ARM64 translation; bukan HP native, bukan semantic QA atau transaksi seller |
| Exact APK privacy hardening | 3/3 PASS. FLAG_SECURE surface actual screenshot redacted; app background clears CSV/plan/snapshot/consent; protected generic composer not persisted and cleared on background | Synthetic records, bukan comprehensive PII detection atau cross-account auth. Redacted marketplace screenshot disengaja (jangan bypass). |
| Exact APK A2A | 8/8 PASS. reject = 0 send, approve once, planner-worker-verifier, hasil dibuka di APK, restart hasil tersimpan dan tanpa duplikasi, RAG nonaktif cache lama tidak tersentuh | Loopback role rig, bukan public VPS/VPN |
| [Legacy 3.56 regression](https://github.com/StrategyG/RusaAi/actions/runs/52799685843) | PASS | Kompatibilitas versi lama, tidak dihitung sebagai field evidence 3.60 |

## Gerbang produksi
Evidence inventory `production_evidence359.py` dijalankan secara lokal pada exact APK SHA di atas dengan manifest 3.60. Exit 2, `NO_GO_EVIDENCE_INCOMPLETE`, coverage 0/7. Tidak ada telepon fisik/PC target terhubung; versi pilot tidak boleh menggantikan bukti ini.
1. Native ARM64 physical install & upgrade preserves data — BLOCKED.
2. Owner release signature verified — BLOCKED.
3. 20 cold-start nyata/OEM background kill — BLOCKED.
4. Soak 2h target i5/8 GB, CPU only (*bukan* VM cloud) — BLOCKED.
5. Cross-account/privacy/export including live authorized connector — BLOCKED.
6. Independent semantic quality review and abstention — BLOCKED.
7. One real seller workflow, validated data, action receipts and business value — BLOCKED.
Optional external Colab/Drive, OAuth Notion dan actual VPS deployment tetap terpisah, tidak boleh diiklankan sebagai live production. Tidak ada paid infra, upload/publish otomatis, atau pengiriman data klien.

## Perbaikan yang terbukti
- Dedicated marketplace panel + exact approval protected by Android FLAG_SECURE; screenshot hitam sebenarnya diverifikasi. Ordinary chats still visible. Raw draft protected recognized content not stored; clearing snapshot on background prevents stale export. No promise to scrub arbitrary customer PII or third-party keyboard.
- Field kit with explicit isolated HP ADB and native Linux target soak, hash+certificate check, no secret sharing; smoke code and device parser tested, field gate remains BLOCKED.
- 334 lint warnings remain; investigate actual OEM performance/ANR based on measured data rather than removing durability/safety controls merely to reduce count.

## CI evidence originals
ZIP checksum & CRC verified: runtime artifact 18262336349 SHA `2a81a3c67395549a2e043edc4823612f7e7e789967fe54e71ebf1f1b341c5ef3`; native A2A 18261909178 `81e8e3c02f0a392621ff27be5e0e8d9898431de67e4d34d252aaca7b7ddfe75d`; lint 18262171043 `1a9e7c28e1a37f340c72f406919757d3f68250c0bf207c7c56bc721d1c3b29a0`; native VPS 18261363887 `7882fe25fb2077b1ec4e98cb1ff38ccdae67d5b8edb7d21703df34e78ce71d5c`; Colab 18261247245 `bc2e68642613670f74fde25c1993ea44fbe782bdb70e75ccfe89d033f5791f5f`; UI 18260583408 `4975eee01942eff382580300d1a2371cff4a515e79b62ccf9addd9b61dc28b9b`; Flow 18260009073 `73b21b78da5137299e060c2a6b8cc0876446bce1331907c9c2456feb8f713382`; VPS regression 18259614906 `3cf344d3f969ffca265981b52f670aff8250833f23ecc5ebd6d8117d7b67e72e`. 
