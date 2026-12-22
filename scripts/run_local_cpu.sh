#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if [[ ! -d .venv ]]; then python3 -m venv .venv; fi
source .venv/bin/activate
python -m pip install --upgrade pip
CMAKE_ARGS="-DGGML_NATIVE=ON" python -m pip install -e '.[cpu]'
if [[ -f config/cpu-8gb.env ]]; then
  while IFS='=' read -r key value; do
    [[ "$key" =~ ^[A-Z0-9_]+$ ]] || continue
    if [[ -z "${!key:-}" ]]; then export "$key=$value"; fi
  done < <(grep -E '^[A-Z0-9_]+=' config/cpu-8gb.env)
fi
if [[ -z "${RUSA_MODEL_PATH:-}" || ! -f "${RUSA_MODEL_PATH:-}" ]]; then
  echo "ERROR: model GGUF tidak ditemukan. Atur RUSA_MODEL_PATH; lihat config/cpu-8gb.env.example" >&2
  exit 2
fi
if [[ "${START_VERITY:-1}" == "1" ]]; then
  python -m verity_mcp.server sse &
  VERITY_PID=$!
  trap 'kill "$VERITY_PID" 2>/dev/null || true' EXIT
  sleep 2
fi
python -m rusa_ai.local_runner "$@"
