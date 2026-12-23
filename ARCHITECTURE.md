# Arsitektur RusaAi + MCP Verity (lokal di VPS)

## Tujuan
RusaAi menjadi otak intelligent untuk pengembangan lewat Antigravity di VPS. MCP Verity berjalan efisien di lokal: semua verifikasi berkas/workspace dilakukan di mesin yang sama, tanpa panggilan keluar, output dibatasi, dan jalur dibatasi sandbox workspace.

## Lapisan
1. Antigravity (IDE di display :99, user vps_apps) — antarmuka pengembangan; workspace yang dibuka: /srv/vps_data/workspace/rusa-ai.
2. RusaAi Brain (rusa_ai/brain.py) — planner + executor + verifier: memecah tugas menjadi langkah, memanggil tool Verity, lalu memverifikasi hasil (health, sha256 berkas, struktur proyek) sebelum melaporkan selesai.
3. MCP Verity (verity_mcp/server.py, FastMCP, SSE 127.0.0.1:8100 atau stdio) — tool verifikasi lokal:
   - verity_health: status server, root workspace, waktu naik.
   - workspace_scan: pindai struktur dibatasi kedalaman dan jumlah entri.
   - verify_file: ada/tidak, ukuran, sha256 (16 char), jumlah baris.
   - search_text: pencarian teks terbatas jumlah hasil.
   - project_structure: pohon folder rusa-ai saat ini.
4. VPS Control MCP (127.0.0.1:8000/sse, Bearer MCP_TOKEN dari vault) — kontrol desktop/proses VPS bila diperlukan brain.
5. Persistensi: workspace masuk snapshot Layer 2 (workspace.tar.zst) setiap 15 menit; rahasia tetap di vault terenkripsi, tidak pernah ditulis ke repo ini.

## Alur data
Pengguna/Antigravity -> RusaBrain.plan(task) -> Verity tools (scan/verify/search) -> Brain menyusun hasil -> verifikasi ulang (health + sha256) -> laporan.

## Efisiensi lokal
- Hanya loopback 127.0.0.1; tidak ada token yang dicetak atau disimpan di repo (token dibaca dari env/vault saat runtime).
- Semua listing dibatasi (kedalaman maks 4, entri maks 200, hasil search maks 50).
- Server Verity ringan satu proses FastMCP; mode stdio untuk Antigravity, mode SSE untuk dipakai brain dan pengujian.

## Keamanan
- safe_join: semua path harus di dalam RUSA_WORKSPACE (/srv/vps_data/workspace); traversal ditolak.
- Tidak ada eksekusi shell dari tool Verity; hanya baca + hash.
- Folder proyek dimiliki vps_apps agar Antigravity bisa menulis.

## Peta berkas
rusa-ai/
  README.md, ARCHITECTURE.md, pyproject.toml, mcp.json, .mcp.json
  rusa_ai/__init__.py, config.py, verity_client.py, brain.py
  verity_mcp/server.py
  tests/test_smoke.py

## Policy/Audit MVP 0.1

Setiap panggilan tool brain melewati PolicyEngine (allowlist read-only, deny path rahasia/.git/credentials, deny escape di luar workspace) dan dicatat AuditLog hash-chain append-only JSONL di audit/audit.jsonl (di-gitignore). Hasil run menyertakan ringkasan policy dan audit (entries, chain_ok).
