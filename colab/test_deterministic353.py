"""Actual generated notebook source gates, simulated mount/no inference."""
import json,sys,tempfile,types
from pathlib import Path
from flow_checkpoint352 import Journal
root=Path(__file__).resolve().parent
count=0
def check(name,cond):
 global count
 assert cond,name
 count+=1;print("PASS",name)
def reject(name,fn):
 try:fn()
 except ValueError as e:check(name,"Tugas kritis ditahan" in str(e))
 else:raise AssertionError(name)
def code(name):return "".join(json.loads((root/name).read_text())["cells"][1]["source"])
manual=code("RusaAi_Gratis_Satu_Run_353.ipynb")
flow=code("RusaAi_Flow_Checkpoint_353.ipynb")
compile(manual,"manual","exec");compile(flow,"flow","exec");check("both actual notebook cells parse",True)
reject("manual margin blocked before model",lambda:exec(manual.replace('pesan = ""','pesan = "hitung margin harga 100000"'),{}))
reject("manual arithmetic blocked before model",lambda:exec(manual.replace('pesan = ""','pesan = "2 + 3"'),{}))
with tempfile.TemporaryDirectory() as d:
 fake=types.ModuleType("google.colab");fake.drive=types.SimpleNamespace(mount=lambda path: None)
 google=types.ModuleType("google");google.colab=fake
 sys.modules["google"]=google;sys.modules["google.colab"]=fake
 j=Journal(Path(d)/"RusaAi_Flow","qc");old=j.create(["Hitung margin usaha","Tulis draf"])[1]
 src=flow.replace('Path("/content/drive/MyDrive")','Path('+repr(d)+')').replace('proyek = "proyek-demo"','proyek = "qc"')
 attempt=src.replace('tindakan = "Pulihkan"','tindakan = "Buat draf AI"').replace('id_tugas = ""','id_tugas = "t001"').replace("konfirmasi_simpan = False","konfirmasi_simpan = True",1)
 reject("Flow task blocked before model",lambda:exec(attempt,{}))
 check("blocked generation leaves exact checkpoint",j.read()[1]==old)
 env={};exec(src,env)
 check("same 3.52 journal restores in 3.53 notebook",env["result"][1]==old)
print("COLAB DETERMINISTIC",str(count)+"/"+str(count),"PASS")
