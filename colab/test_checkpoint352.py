#!/usr/bin/env python3
"""Real filesystem tests including killed subprocess with partial journal write.
Google Drive mount is a synthetic adapter; this is not live Google testing.
"""
import hashlib
import json
import subprocess
import sys
import tempfile
import types
from pathlib import Path
from flow_checkpoint352 import Journal, canonical, digest

count=0
def check(label,condition):
    global count
    assert condition,label
    count+=1;print("PASS",label)
def reject(label,fn):
    try:fn()
    except (ValueError,OSError):check(label,True)
    else:raise AssertionError(label)

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    j=Journal(root,"apk")
    reject("path traversal",lambda:Journal(root,"../outside"))
    reject("not created",lambda:j.update("t001","","","test"))
    reject("empty task plan",lambda:j.create([]))
    s,h,_=j.create(["Coding","Testing","Review"])
    check("created 3 pending",len(s["tasks"])==3 and s["generation"]==0)
    reject("duplicate project",lambda:j.create(["overwrite"]))
    reject("skip task",lambda:j.update("t002","","","test"))
    reject("blank evidence",lambda:j.update("t001","",""," "))
    reject("invalid external task id",lambda:j.update("t001","","https://evil/path"))
    reject("oversize",lambda:j.update("t001","x"*16001,""))
    s,h,_=j.update("t001","public class Demo {}","agent-42")
    check("draft saved without completion",s["tasks"][0]["state"]=="menunggu" and s["tasks"][0]["artifact"]=="public class Demo {}")
    reject("stale generation after inference",lambda:j.update("t001","stale","","",expected="0"*64))
    s,h,_=j.update("t001","","","verified compile exit 0")
    check("completion preserves existing artifact and A2A ref",s["tasks"][0]["artifact"]=="public class Demo {}" and s["tasks"][0]["a2a_ref"]=="agent-42")
    check("first step complete",s["tasks"][0]["state"]=="selesai")
    reject("completed task cannot repeat",lambda:j.update("t001","",""))
    s,h,_=j.update("t002","2 of 3 tests passed","a2a-test")
    check("test partial saved",s["tasks"][1]["state"]=="menunggu")
    p=j.path/"0004-crash.json"
    code="import os,sys; f=open(sys.argv[1],'wb'); f.write(b'{\"state\":'); f.flush(); os.fsync(f.fileno()); os._exit(99)"
    rc=subprocess.run([sys.executable,"-c",code,str(p)]).returncode
    check("abrupt child process termination",rc==99)
    # A fresh interpreter, no RAM retained.
    code="import sys,json; from flow_checkpoint352 import Journal; s,h,d=Journal(sys.argv[1],'apk').read(); print(json.dumps([s,h,d]))"
    restored=json.loads(subprocess.check_output([sys.executable,"-c",code,tmp],cwd=Path(__file__).parent))
    check("fresh interpreter resumes exact valid checkpoint",restored[0]==s and restored[1]==h and restored[2]==1)
    check("completed task and partial test restored",restored[0]["tasks"][0]["state"]=="selesai" and restored[0]["tasks"][1]["artifact"]=="2 of 3 tests passed" and restored[0]["tasks"][1]["a2a_ref"]=="a2a-test")
    j=Journal(root,"apk")
    s,h,d=j.update("t002","3/3 passed","a2a-test","checked exit 0")
    check("resume advances only pending task",s["generation"]==4 and d==1 and s["tasks"][0]["evidence"]=="verified compile exit 0")
    s,h,_=j.update("t003","release candidate","","manual review")
    check("all done",all(t["state"]=="selesai" for t in s["tasks"]))
    reject("done project not repeated",lambda:j.update("t003","",""))
    # Latest torn or corrupted checkpoint falls back, older valid generation stays.
    newest=next(j.path.glob("0005-*"))
    newest.write_bytes(b"corrupt")
    s2,h2,d=j.read()
    check("corrupt tail fallback",s2["generation"]==4 and d==2)
    middle=next(p for p in j.path.glob("0002-*"))
    middle.write_bytes(b"corrupt")
    reject("corruption in middle fails closed",j.read)
    other=Journal(root,"fork")
    s,h,_=other.create(["one"])
    s,h,_=other.update("t001","one","")
    s["tasks"][0]["artifact"]="different"
    (other.path/"fork.json").write_bytes(canonical({"state":s,"sha256":digest(s)}))
    reject("writer conflict fails closed",other.read)
    broken=Journal(root,"broken");broken.path.mkdir();(broken.path/"bad.json").write_text("{")
    reject("no valid checkpoint never silently recreated",lambda:broken.create(["new"]))
    # Exact notebook form entry, simulated mount only.
    nb=json.loads(Path(__file__).with_name("RusaAi_Flow_Checkpoint.ipynb").read_text())
    source="".join(nb["cells"][1]["source"])
    compile(source,"notebook","exec")
    fake=types.ModuleType("google.colab")
    fake.drive=types.SimpleNamespace(mount=lambda where: None)
    google=types.ModuleType("google");google.colab=fake
    sys.modules["google"]=google;sys.modules["google.colab"]=fake
    source=source.replace('Path("/content/drive/MyDrive")','Path('+repr(str(root))+')')
    src=source.replace('tindakan = "Pulihkan"','tindakan = "Buat proyek"').replace('proyek = "proyek-demo"','proyek = "notebook"').replace('daftar_tugas = ""','daftar_tugas = "Coding\\nTesting"')
    reject("notebook form writes require consent",lambda:exec(src,{}))
    exec(src.replace("konfirmasi_simpan = False","konfirmasi_simpan = True"),{})
    check("actual notebook form creates checkpoint",Journal(root/"RusaAi_Flow","notebook").read()[0]["generation"]==0)
    src=source.replace('tindakan = "Pulihkan"','tindakan = "Simpan progres"').replace('proyek = "proyek-demo"','proyek = "notebook"').replace('id_tugas = ""','id_tugas = "t001"').replace('artefak = ""','artefak = "draft from notebook"').replace("konfirmasi_simpan = False","konfirmasi_simpan = True")
    exec(src,{})
    check("actual notebook saves partial artifact",Journal(root/"RusaAi_Flow","notebook").read()[0]["tasks"][0]["artifact"]=="draft from notebook")
    env={};exec(source.replace('proyek = "proyek-demo"','proyek = "notebook"'),env)
    check("actual notebook restore in fresh namespace",env["result"][0]["tasks"][0]["artifact"]=="draft from notebook")
print("FLOW CHECKPOINT",str(count)+"/"+str(count),"PASS (local filesystem and simulated Drive mount; no live Google)")
