# RusaAi A2A Multi-Agent Coordinator v2.0 (Tanpa MCP — Pure HTTPS JSON + FastAPI)

Seluruh ketergantungan MCP telah dihilangkan. RusaAi kini berkoordinasi dengan agen AI eksternal (produksi video & marketing) menggunakan **HTTP/HTTPS JSON A2A langsung** (`rusa_agents/a2a_coordinator/`) dan route **FastAPI** native (`/v1/a2a/*`).

## Komponen Utama
- `config/external_agents.a2a.json`: Registri agen eksternal via `endpoint_url` HTTPS JSON biasa + `allowed_actions` (tanpa `/mcp`).
- `rusa_agents/a2a_coordinator/http_client.py`: Klien HTTPS JSON standar (`POST` + `Authorization: Bearer` + `X-Trace-Id` + `X-Idempotency-Key`).
- `rusa_agents/a2a_coordinator/router.py`: Orkestrator *Generate -> Surgical QC -> Auto-Revise* dengan *bounded retry* dan gerbang *fail-closed*.
- `rusa_agents/a2a_coordinator/fastapi_routes.py`: Endpoint FastAPI (`/v1/a2a/agents`, `/v1/a2a/coordinate`, `/v1/a2a/metrics`).
- `rusa_agents/a2a_coordinator/qc_telemetry.py` & `sft_flywheel.py`: Metrik Prometheus dan ekspor JSONL otomatis untuk melatih `RusaAi-Edge-1.54B`.

## Pemasangan di `StrategyG/RusaAi`
1. Ekstrak arsip ke root repositori pada branch fitur Anda.
2. Salin `.env.a2a-coordinator.example` ke `.env` dan isi endpoint HTTPS serta Bearer token (32–512 karakter) tiap agen.
3. Pasang router di FastAPI gateway (`llm-project/serve/app.py`):
   ```python
   from rusa_agents.a2a_coordinator.fastapi_routes import build_a2a_router
   app.include_router(build_a2a_router("config/external_agents.a2a.json"))
   ```
4. Jalankan pengujian: `pytest -q tests/test_a2a_coordinator.py`.
