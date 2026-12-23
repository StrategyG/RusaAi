# RusaAi CPU8 v2 — review and evidence

Base artifact: `RusaAi-CPU8-local-patch.zip` (SHA-256 `07c1519ad81dc045f3dd51e553cf5df9038c096bab359d82bab36d156405df62`). Target: branch `StrategyG/RusaAi`. This package is an overlay and unified diff; it is not a Git commit.

## Material v2 changes
- Process-isolated llama.cpp worker; hard process termination on load/inference timeout, worker crash, low available RAM, swap growth, or memory PSI pressure.
- Admission estimate includes GGUF size + explicit KV budget + runtime/batch overhead + OS reserve; reads Linux MemAvailable and cgroup-v2 headroom; blocks if swap already used >512 MiB or PSI pressure is high.
- Strict CPU profile validation: context 512..2048, threads 1..4 (default 2), batch 32..64 (default 64); `n_gpu_layers=0`, `GGML_CUDA=OFF`.
- GGUF magic/version/file-size checks and optional SHA-256 for primary and fallback models.
- Explicit ChatML format for Qwen2.5 Instruct.
- Deterministic tool response-contract checks; no model self-certification; tool schemas and PolicyEngine checked before every MCP call.
- Audit chain verified before every append; append rejected after tampering; Linux file lock serializes writers.
- Real-GGUF smoke test and benchmark scripts.

## Tests executed in this environment
`PYTHONPATH=. pytest -q`: **18 passed**. `compileall`: PASS. `bash -n` on both shell scripts: PASS. `scripts/check_cpu_env.py`: PASS.

`scripts/smoke_gguf.py`: **NOT VERIFIED**, exit code 4 because no GGUF model file is present in this environment. No actual llama.cpp native build, GGUF load, Qwen tokenizer/template, throughput, RSS peak, i5 Gen 6, or 8GB hardware run has been demonstrated here.

## Important limitations
- KV-cache value is a conservative configurable budget, not parsed from GGUF architecture metadata; model size plus budgets is an estimate, not a hard memory reservation.
- Runtime checks Linux `/proc`; cgroup-v2 support is implemented, cgroup-v1 is not. PSI may be unavailable on some kernels.
- Process termination is stronger than coroutine cancellation but not an instantaneous real-time guarantee.
- Deterministic verification checks response contracts and selected fields; it does not prove semantic correctness of arbitrary codebase conclusions.
- Hash chain is tamper-evident, not tamper-proof if an attacker can rewrite the entire log. Anchor exported head hashes externally for stronger assurance.
- Existing MCP service remains read-only; v2 does not add shell execution or file writes.
- Native build may fail on unsupported Python/compiler/CMake combinations; this requires target-machine verification.

## Production-candidate gate
Not met yet. Require on the actual 8GB i5 Gen 6 host: successful native build; real primary GGUF load and inference; fallback test; 3+ benchmark repetitions; no OOM/worker crash; no sustained swap growth; >=1.5GiB available RAM headroom at peak; no timeout; measured median >=2 completion tokens/s (or documented product SLA); audit tamper test; all repository tests pass. Repeat under normal background workload.
