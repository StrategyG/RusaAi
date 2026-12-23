#!/bin/sh
# Launcher satu klik: RusaAi + Verity + Zero-Cost Studio (web lokal, Rp0)
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ -f "$SCRIPT_DIR/webapp/server.py" ]; then
  ROOT="$SCRIPT_DIR"
elif [ -f "$SCRIPT_DIR/../webapp/server.py" ]; then
  ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
else
  echo "Folder webapp tidak ditemukan di dekat launcher ini." >&2
  exit 1
fi
cd "$ROOT"
PY=""
for cand in python3 python; do
  if command -v "$cand" >/dev/null 2>&1; then PY="$cand"; break; fi
done
if [ -z "$PY" ]; then
  echo "Python 3.10+ tidak ditemukan. Pasang Python lalu jalankan lagi." >&2
  exit 1
fi
echo "Menjalankan aplikasi di http://127.0.0.1:8765/ (Ctrl+C untuk berhenti)"
exec "$PY" -m webapp "$@"
