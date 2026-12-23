# RusaAi CPU-only profile: 8GB RAM / Intel i5 Gen 6

## Status and design limits

This is a conservative candidate configuration, not a claim of verified performance on every i5 Gen 6 SKU. Default: Qwen2.5-1.5B-Instruct GGUF Q4_K_M, context 2048, threads 2, batch 64, GPU layers 0. Fallback GGUF 0.5B is attempted only when configured. CPU-only is enforced by `n_gpu_layers=0` and the install script sets `GGML_CUDA=OFF`.

## Memory admission

Before loading, the runtime checks Linux `MemAvailable`, cgroup-v2 headroom when present, swap already used, and memory PSI. It estimates `GGUF file size + KV budget + runtime/batch overhead + OS reserve`. During generation it monitors available RAM, swap growth, and PSI; if thresholds are crossed, it terminates the isolated worker process. This is conservative accounting, not a hard OS memory limit: mapped pages, allocator behavior, kernel caches, and concurrent workloads can still differ. For stronger containment, run under a dedicated systemd/cgroup memory limit and leave additional headroom.

KV budget defaults to 384 MiB for context 2048. It is a configurable safety budget, not a parsed exact architecture-derived KV size. Do not increase context/batch on an 8GB machine without measuring peak RSS and swap.

## Model integrity and chat template

The loader checks GGUF magic, supported header version (2/3), file size and optional SHA-256 (`RUSA_MODEL_SHA256`; fallback uses `RUSA_FALLBACK_MODEL_SHA256`). Obtain the checksum from a trusted publisher channel; never copy an unverified checksum from an arbitrary mirror. The worker selects `chat_format='chatml'`, appropriate for Qwen2.5 Instruct. GGUF metadata/template variations remain possible; the real smoke test is required after download.

## Install and run (Linux)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
cp config/cpu-8gb.env.example config/cpu-8gb.env
# Download the two GGUFs into models/ from a trusted model publisher.
./scripts/install_cpu_runtime.sh
pytest -q
./scripts/smoke_gguf.py
./scripts/benchmark_cpu.py
./scripts/run_local_cpu.sh "Audit struktur workspace dan laporkan bukti yang ditemukan"
```

The build script requires Python >=3.10, CMake, a C++ compiler and Python headers. Native compilation may fail on old toolchains; the script reports missing prerequisites and keeps parallel compilation at 2. No CUDA is required or enabled. If compilation fails, inspect the first CMake/compiler error; do not assume a wheel exists for the host ABI.

## Timeout and cancellation

llama.cpp runs in a dedicated child process. Load timeout, inference timeout, memory pressure, swap growth, or worker crash causes process termination. This is materially safer than cancelling an asyncio task, but OS scheduling/termination is not an instantaneous real-time guarantee. A terminated worker is not automatically restarted within the same request.

## Finishing and trust boundaries

The model proposes a bounded plan. Tool names and argument keys are allowlisted again in Python, then every call is evaluated by the existing PolicyEngine. Workspace/MCP outputs are untrusted data and are never fed into the planner. The LLM does not verify its own execution. Completion requires deterministic response-contract checks for every step. These checks prove response shape and limited conditions, not semantic truth of arbitrary repository claims. Summary prose is non-authoritative; structured `status`, `steps[].verified`, and audit evidence are authoritative.

## Audit

AuditLog verifies the complete chain before every append and rejects writes after detected corruption. File locking serializes writers on Linux. Hash chaining is tamper-evident, not tamper-proof: an attacker able to rewrite the entire log can recompute it. Export/anchor the chain head to a separate trusted system for stronger integrity.

## Hardware validation protocol

On the actual target (8GB, exact i5 SKU, Linux distro/kernel): close memory-heavy apps; record `lscpu`, `free -h`, `swapon --show`; run tests, real GGUF smoke, then benchmark three prompts at least three times. Record load seconds, worker RSS, available RAM before/after, completion tokens/s, swap delta, and whether the process survives. Repeat with normal background load. Do not mark production-candidate until no OOM, no sustained swap growth, no timeout, peak worker RSS leaves >=1.5GiB system headroom, and median throughput is acceptable for the intended task. Suggested initial acceptance: >=2 tokens/s median, but adjust to actual product SLA.
