#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; cd "$ROOT"
for cmd in python3 cmake c++; do
  if ! command -v "$cmd" >/dev/null 2>&1; then echo "ERROR: $cmd tidak ditemukan. Instal build-essential, cmake, python3-dev." >&2; exit 2; fi
done
python3 - <<'PY'
import sys
if sys.version_info < (3,10): raise SystemExit('Python >=3.10 diperlukan')
print('Python',sys.version)
PY
[[ -d .venv ]] || python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install -e '.[dev]'
# Explicitly disable CUDA; cap parallel compilation to avoid exhausting 8GB RAM.
CMAKE_BUILD_PARALLEL_LEVEL=2 CMAKE_ARGS="-DGGML_NATIVE=ON -DGGML_CUDA=OFF" \
  python -m pip install --no-cache-dir 'llama-cpp-python>=0.3.8,<0.4'
python - <<'PY'
import llama_cpp
print('llama-cpp-python import OK:',getattr(llama_cpp,'__version__','unknown'))
PY
