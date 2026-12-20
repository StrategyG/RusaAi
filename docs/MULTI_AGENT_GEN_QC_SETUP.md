# RusaAi Multi-Agent Coordinator v2.0 (Generate -> Surgical QC -> Telemetry -> SFT Flywheel)

Versi 2.0 memperbaiki tiga celah arsitektur dari v1.1 dan mengintegrasikan langsung *flywheel* dataset untuk `RusaAi-Edge-1.54B`:

1. **Surgical Stage-Targeted Revision:** Saat QC mengembalikan `revise` (misalnya hanya `hook_and_retention` atau `utm_and_tracking_integrity`), RusaAi hanya mengulang tahap yang terdampak (`copy_and_funnel`) dan memakai ulang artefak tahap lain (tidak me-render ulang video GPU secara sia-sia).
2. **Idempotent Retry + Fail-Closed:** Setiap amplop A2A v2.0 membawa `idempotency_key` (SHA-256) dengan *bounded exponential backoff* untuk gangguan jaringan sementara sebelum tetap berhenti *fail-closed* jika kegagalan permanen.
3. **SFT Dataset Flywheel (`rusa_mcp/sft_flywheel.py`):** Setiap siklus `Generate -> QC (revise) -> Auto-Revise -> Approved` otomatis diekspor ke `data/sft_flywheel/qc_trajectories.jsonl` sebagai bahan latih *fine-tuning* `RusaAi-Edge-1.54B`.
4. **Telemetry & Prometheus (`rusa_mcp/qc_telemetry.py`):** Mencatat `first_pass_qc_rate`, `avg_revision_rounds`, `stages_skipped_by_surgical_revision`, dan latensi tiap agen eksternal.

## Cara Push ke GitHub (`StrategyG/RusaAi`) dalam 1 Perintah
Ekstrak isi arsip ke root repositori lokal Anda, lalu jalankan:
```bash
chmod +x scripts/push_orchestrator_branch.sh
./scripts/push_orchestrator_branch.sh
```
