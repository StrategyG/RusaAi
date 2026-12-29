#!/usr/bin/env python3
"""Exact notebook CPU inference + recovery, substituting only mount/path.
Run in prepared local CPU Python environment. Official model downloaded by
notebook if not cached; no Google account, no real Drive, synthetic data only.
"""
import argparse
import json
import subprocess
import sys
import tempfile
import types
from pathlib import Path

NOTEBOOK=Path(__file__).resolve().parents[1]/"colab/RusaAi_Flow_Checkpoint.ipynb"

def worker(action,root):
    source="".join(json.loads(NOTEBOOK.read_text())["cells"][1]["source"])
    fake=types.ModuleType("google.colab")
    fake.drive=types.SimpleNamespace(mount=lambda path: print("SIMULATED DRIVE MOUNT"))
    google=types.ModuleType("google");google.colab=fake
    sys.modules["google"]=google;sys.modules["google.colab"]=fake
    source=source.replace('Path("/content/drive/MyDrive")','Path('+repr(str(root))+')')
    source=source.replace('tindakan = "Pulihkan"',f'tindakan = {action!r}').replace('proyek = "proyek-demo"','proyek = "real-cpu-qc"')
    source=source.replace('daftar_tugas = ""','daftar_tugas = "Jawab angka saja: 2 + 3 = ?\\nTesting"').replace('id_tugas = ""','id_tugas = "t001"')
    if action in ("Buat proyek","Buat draf AI"):
        source=source.replace("konfirmasi_simpan = False","konfirmasi_simpan = True",1)
    env={};exec(compile(source,"actual_notebook","exec"),env)
    s,h,d=env["result"]
    assert s["tasks"][0]["state"]=="menunggu"
    if action=="Buat proyek":assert s["generation"]==0
    else:assert s["generation"]==1 and s["tasks"][0]["artifact"].strip() and d==0
    print("REAL NOTEBOOK",action,"PASS",h)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--worker",choices=["Buat proyek","Buat draf AI","Pulihkan"]);p.add_argument("--root",type=Path);a=p.parse_args()
    if a.worker:
        assert a.root is not None
        worker(a.worker,a.root)
    else:
        with tempfile.TemporaryDirectory(prefix="rusaai-flow-qc-") as d:
            results=[]
            for action in ("Buat proyek","Buat draf AI","Pulihkan"):
                stdout=subprocess.check_output([sys.executable,__file__,"--worker",action,"--root",d],text=True)
                print(stdout,end="");results.append(stdout.splitlines()[-1].split()[-1])
            assert results[1]==results[2]
            print("CPU NOTEBOOK RECOVERY 3/3 PASS; exact hash persisted across processes; Google Drive mount simulated")
