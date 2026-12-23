#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; cd "$ROOT"
[[ -d .venv ]] || { echo 'ERROR: .venv belum ada. Jalankan scripts/install_cpu_runtime.sh' >&2; exit 2; }
source .venv/bin/activate
if [[ -f config/cpu-8gb.env ]]; then
  while IFS='=' read -r key value; do
    [[ "$key" =~ ^[A-Z0-9_]+$ ]] || continue
    if [[ -z "${!key:-}" ]]; then export "$key=$value"; fi
  done < <(grep -E '^[A-Z0-9_]+=' config/cpu-8gb.env)
fi
python scripts/check_cpu_env.py
if [[ "${START_VERITY:-1}" == "1" ]]; then
  python -m verity_mcp.server sse & VERITY_PID=$!
  trap 'kill "$VERITY_PID" 2>/dev/null || true' EXIT
  sleep 2
fi
python -m rusa_ai.local_runner "$@"
