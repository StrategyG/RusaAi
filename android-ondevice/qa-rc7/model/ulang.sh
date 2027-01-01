set -eu
export PYTHONPATH="$PWD/deps" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 uji.py create;sha256sum uji.py kasus.json >beku.sha256
for pair in '0 1' '2 3';do
 for i in $pair; do python3 -u uji.py "$i" >"run-$i.log" 2>&1 & done
 wait
 for i in $pair;do test "$(wc -l <pred-$i.jsonl)" = 100 || { tail -6 run-$i.log;exit 1; };done
done
sha256sum -c beku.sha256;python3 uji.py score >skor.txt;cat skor.txt
