# RusaAi — Produk Lokal Zero-Cost

RusaAi adalah orkestrator AI lokal untuk VPS/komputer pribadi: otak planner-executor-verifier di atas MCP Verity (tool verifikasi read-only) dan model GGUF kecil yang berjalan CPU-only. Biaya runtime nol: tidak ada API berbayar, tidak ada telemetri; semua data tetap di mesin pengguna.

## Yang dijual (lisensi perangkat lunak, bukan layanan per token)
- Instalasi terkelola di VPS pengguna (setup, model, MCP, policy/audit).
- Paket tim kecil: multi-workspace, policy kustom, laporan audit berkala.
- Dukungan dan pembaruan versi.

## Kemampuan teruji
- Brain + Verity: tugas struktur/search/verify selesai 1,4–2,2 detik dengan verifikasi sha256.
- Policy gate menolak akses rahasia (POL-DENY-SECRET); audit hash-chain dapat diverifikasi.
- Model lokal Qwen2.5-1.5B Q4_K_M: load 3–4,4 detik, inferensi 2,4–3,4 token/detik di CPU 2 thread — cocok untuk tugas pendek terstruktur, wajib diverifikasi deterministik sesudahnya.
- `rusa-doctor`: diagnosis instalasi satu perintah.

## Batasan jujur
- Model 1.5B bukan pengganti model besar untuk penalaran bebas panjang; nilai jual utama adalah verifikasi lokal, audit, dan biaya nol.
