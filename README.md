# RusaAi

RusaAi adalah otak intelligent (orchestrator) yang bekerja di dalam workspace VPS dan memakai MCP Verity sebagai lapisan verifikasi lokal.

## Arsitektur singkat
- rusa_ai/brain.py — RusaBrain: merencanakan tugas, memanggil Verity, memverifikasi hasil.
- rusa_ai/verity_client.py — klien MCP SSE ke Verity lokal (127.0.0.1:8100).
- verity_mcp/server.py — server MCP Verity (FastMCP): health, workspace_scan, verify_file, search_text, project_structure.
- mcp.json / .mcp.json — konfigurasi MCP untuk Antigravity: verity-rusa (stdio) + vps-control (SSE 127.0.0.1:8000).

## Menjalankan
- Verity SSE: python3 verity_mcp/server.py sse (port 8100)
- Brain smoke: python3 -m rusa_ai.brain "Buka workspace RusaAi dan kerjakan arsitekturnya"

Detail lengkap ada di ARCHITECTURE.md.

## Policy/Audit MVP 0.1

Setiap panggilan tool brain melewati PolicyEngine (allowlist read-only, deny path rahasia/.git/credentials, deny escape di luar workspace) dan dicatat AuditLog hash-chain append-only JSONL di audit/audit.jsonl (di-gitignore). Hasil run menyertakan ringkasan policy dan audit (entries, chain_ok).

## Finisher lokal CPU-8GB (patch ChatGPT CPU8)

Patch CPU8 menambah finisher model lokal terbatas CPU saja: `rusa_ai/local_model.py`, `rusa_ai/finisher.py`, `rusa_ai/local_runner.py`, skrip `scripts/run_local_cpu.sh`, contoh `config/cpu-8gb.env.example`, dan tes `tests/test_finisher.py` + `tests/test_local_model_cpu.py`. Detailnya di `README_CPU8.md` dan `APPLY.md`. Semua panggilan tool tetap melewati PolicyEngine/AuditLog MVP 0.1.

## Patch v2 CPU8

Patch v2 (overlay) memperbarui finisher lokal CPU: validasi GGUF + SHA-256 opsional, hardening integritas audit (kanonikalisasi JSON, AuditIntegrityError), skrip benchmark/check-env/smoke, dan review di `V2_REVIEW.md`. Detail di `README_CPU8.md`. Semua panggilan tool tetap melewati PolicyEngine/AuditLog MVP 0.1.

## SOUL, memori, keamanan akun
- `SOUL.md` configurable (name/role/tone/language) dimuat `rusa_ai.soul.load_context()` bersama `INSTRUCTIONS.md` + `MEMORY.md` (dapat diedit operator; file asli gitignored, template `*.example.md`).
- Akun: `rusa_ai.accounts.AccountRegistry` hanya menyimpan label+email+platform (chmod 600, gitignored `storage/`); password/token/cookie/OTP ditolak, email tampil ter-mask, namespace terisolasi per akun.
- `rusa_ai.redact` meredaksi email/token/Bearer dari output/konteks; catatan memori berisi rahasia ditolak.
