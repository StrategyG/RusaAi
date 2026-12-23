# Bundle RusaAi + Zero-Cost Studio (Verity BI ter-pin)

Satu repo bundle hasil G1 (23 Des 2026): RusaAi routing T0-T4 + policy/audit + Zero-Cost Studio MCP v0.3.0. Verity BI direferensikan di `VERITY-PIN.md` (commit 4781827), tidak disalin. Model lokal 1,5B di luar jalur kritis dan tidak termasuk paket. Lisensi/harga: BLOCKED, lihat `LICENSE-NOTE.md` — belum boleh dijual.

## Instalasi bersih (G2)
Prasyarat: Python >=3.10, tanpa GPU, biaya Rp0.
```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
export RUSA_WORKSPACE="$PWD/.." RUSA_PROJECT="$PWD"
python3 -m pytest tests/ -q
python3 -m zero_cost_studio
```
Server verifikasi lokal (SSE, port bebas lewat env):
```bash
VERITY_PORT=8100 python3 verity_mcp/server.py sse
```
Verifikasi manifest: `sha256sum -c MANIFEST.sha256`.
Backup: salin folder bundle (tanpa `.venv`); restore: ekstrak salinan lalu ulangi instalasi di atas. Uninstall: hapus folder bundle dan `.venv` di dalamnya.

---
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

## Autonomous Routing T0-T4 (biaya 0)

`rusa_ai/routing.py`: T0 deterministik, T1 read-only, T2 planning lokal,
T3 approval-gate untuk tulis, T4 deny untuk rahasia/push/merge/deploy.
Detail: `docs/ROUTING_T0_T4.md`. Tes: `tests/test_routing_security.py`.

## SOUL, memori, keamanan akun
- `SOUL.md` configurable (name/role/tone/language) dimuat `rusa_ai.soul.load_context()` bersama `INSTRUCTIONS.md` + `MEMORY.md` (dapat diedit operator; file asli gitignored, template `*.example.md`).
- Akun: `rusa_ai.accounts.AccountRegistry` hanya menyimpan label+email+platform (chmod 600, gitignored `storage/`); password/token/cookie/OTP ditolak, email tampil ter-mask, namespace terisolasi per akun.
- `rusa_ai.redact` meredaksi email/token/Bearer di output/konteks; catatan memori berisi rahasia ditolak.

## Bridge RusaAi -> Zero-Cost Studio MCP
`rusa_ai/studio_bridge.py`: RusaAi menjalankan Zero-Cost Studio MCP
(server eksternal, env `RUSA_STUDIO_SERVER`, default
`~/workspace/zero-cost-studio-mcp/server.py`) lewat policy studio
terpisah (allowlist 10 tool lokal aman, fail-closed; `publish_canva`
dsb. DENY sebelum dikirim) + AuditLog hash-chain bundle.
`run_studio_pipeline(project_root)` menghasilkan master 16:9
terverifikasi disk. Tes: `tests/test_studio_bridge.py`.


## Hybrid Reasoning (orchestrator lokal + model besar finishing)

RusaAi bekerja di lokal (routing T0-T4, policy, audit, SOUL/memori, tool deterministik). Reasoning berat hanya dikerjakan model AI besar di tahap finishing berdasarkan kebutuhan: tugas sederhana tetap lokal, tugas kompleks/keyakinan lokal rendah dieskalasi sekali dengan paket ter-redaksi. Model besar tidak mengeksekusi tool dan tidak menerima rahasia. Tanpa model besar terkonfigurasi statusnya `BLOCKED_NEEDS_BIG_MODEL` dengan paket siap serah. Adapter HTTP opt-in: `allow_external=True` + env `RUSA_BIG_MODEL_URL`/`RUSA_BIG_MODEL` (kunci hanya dari env sesaat, tidak disimpan). Lihat `docs/HYBRID.md`.

## Integrasi payung StrategyG + gerbang layak deploy

RusaAi adalah orchestrator lokal dalam payung StrategyG; Verity MCP
dan Zero-Cost Studio MCP adalah layanan/repo terpisah di VPS (UI hanya
klien lewat gateway backend lokal, token tidak ke browser). Mode Flow
(premium): VPS sendiri untuk kedua MCP + worker berat + jadwal —
belum terverifikasi hidup, status jujur NOT VERIFIED.

Instal → jalan → uji (Python >= 3.10, tanpa GPU, Rp0, stdlib):

```bash
python3 -m unittest discover -s tests   # tes penuh
python3 scripts/cek_rahasia.py .        # pindai rahasia: 0 temuan
python3 scripts/uji_pc_hp.py            # uji satu perintah mesin target
./jalankan-aplikasi.sh                  # UI lokal 127.0.0.1
```

Gerbang layak deploy, backup/restore, rollback, health, degradasi
jujur: `docs/DEPLOY-GATE.md`. Uji PC i5/HP nyata: `docs/UJI-PC-HP.md`.
Keamanan: `SECURITY.md`. Kontribusi/branch/PR: `CONTRIBUTING.md`.
Lisensi repo: **Apache-2.0** (`LICENSE`, `NOTICE`, cakupan di
`LICENSE-NOTE.md`). Layanan Mode Flow dan repo Verity BI terpisah
tidak ikut; bundle/layanan berbayar belum boleh dijual sampai
keputusan komersial pemilik tertulis.
