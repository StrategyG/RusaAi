#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/../deps" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum -c kartu.sha256
for i in 0 1 2 3;do python3 -u uji_kartu.py "$i" >"run-$i.log" 2>&1;done
python3 uji_kartu.py score >skor.txt
cat skor.txt
