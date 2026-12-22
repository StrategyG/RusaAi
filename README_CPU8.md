# RusaAi local CPU-only profile (Intel i5 Gen 6 / 8 GB RAM)

This patch adds an optional local GGUF inference path to the existing Python + MCP Verity branch. It does not replace the existing brain, policy, audit, or MCP server.

## Profile

- Suggested starting model: Qwen2.5-1.5B-Instruct GGUF Q4_K_M (download the model file separately from its official model publisher; verify its checksum and license).
- `n_ctx=2048`, `n_threads=4`, `n_batch=128`, `n_gpu_layers=0`, mmap enabled, mlock disabled.
- Model file hard cap: 2300 MiB; default free-memory admission: model file size + 2048 MiB.
- No CUDA, GPU, Docker, cloud API, or Ollama requirement.
- The adapter is lazy-loaded, tries the optional smaller fallback model when the primary model is missing or fails RAM admission, and otherwise fails with actionable errors.

## Install and run

```bash
python3 -m venv .venv
source .venv/bin/activate
CMAKE_ARGS="-DGGML_NATIVE=ON" pip install -e '.[cpu]'
cp config/cpu-8gb.env.example config/cpu-8gb.env
# Set RUSA_MODEL_PATH to the actual GGUF file; keep the model outside Git.
export RUSA_MODEL_PATH="$PWD/models/qwen2.5-1.5b-instruct-q4_k_m.gguf"
./scripts/run_local_cpu.sh "Audit struktur workspace dan verifikasi README"
```

The script starts the existing Verity SSE server on loopback by default. Set `START_VERITY=0` if it is already running. The current Verity tools are read-only; this finisher can inspect, search, and verify local workspace state, but cannot modify code or execute arbitrary shell commands. That is an intentional safety boundary, not an autonomous coding executor.

## Tests

```bash
pip install -e '.[dev]'
pytest -q tests/test_smoke.py tests/test_policy_audit.py tests/test_local_model_cpu.py tests/test_finisher.py
```

## Performance expectations

1.5B Q4 is a practical starting point for 8 GB RAM; actual token throughput depends on CPU SKU, memory bandwidth, cooling, compiler flags, and background load. Keep the context at 2048 initially. If swapping or OOM occurs, lower context to 1024, batch to 64, or choose a smaller Q4 model. Do not increase model size as a substitute for decomposition/verification.
