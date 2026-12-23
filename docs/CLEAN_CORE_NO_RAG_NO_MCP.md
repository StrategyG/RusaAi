# Perbaikan Arsitektur RusaAi: Standalone AI + Direct A2A (Tanpa RAG & Tanpa MCP)

Berdasarkan inspeksi langsung repositori `StrategyG/RusaAi` (branch `main`):
- **Sudah bersih (0 referensi RAG/MCP):** `docker-compose.yml`, `llm-project/serve/app.py`, `llm-project/serve/model_runtime.py`, dan `rusa_agents/tool_gateway.py`.
- **Titik sisa RAG & MCP yang dibersihkan paket ini:**
  1. Direktori `rusa_mcp/` dan `rusa_knowledge/`
  2. File build `Dockerfile.rag-mcp`, `requirements-rag-mcp.txt`, `requirements-rag-worker.txt`
  3. Tool allowlist `search_knowledge`, `get_document`, `list_collections` di `rusa_agents/agent_tools.py`
  4. Variabel `RUSA_RAG_*`, `RUSA_KNOWLEDGE_*`, `RUSA_EMBEDDING_*`, `RUSA_MCP_*` di `.env.example`

## Cara Menjalankan Perbaikan di Repositori Lokal
1. Ekstrak arsip ini ke root repositori `StrategyG/RusaAi`.
2. Jalankan skrip pembersihan otomatis (membuat branch baru `fix/rusaai-core-no-rag-no-mcp`, tidak menyentuh `main`):
   ```bash
   chmod +x scripts/strip_rag_and_mcp.sh
   ./scripts/strip_rag_and_mcp.sh
   ```
3. Pasang router A2A langsung (tanpa MCP/RAG) di `llm-project/serve/app.py`:
   ```python
   from rusa_agents.a2a_coordinator.fastapi_routes import build_a2a_router
   app.include_router(build_a2a_router("config/external_agents.a2a.json"))
   ```
4. Commit dan push ke branch `fix/rusaai-core-no-rag-no-mcp`, lalu buka Pull Request ke `main`.
