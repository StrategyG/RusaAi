"""Penyimpanan VPS berbasis folder Drive Project.
Struktur: vps-storage/{workspace,apps,db,backups,manifest.json}
Load saat Colab jalan: mount Drive -> restore snapshot terbaru -> jalankan.
Snapshot: tar.zst terenkripsi opsional, checksum SHA-256, rotasi 3.
"""
import hashlib, json, os, subprocess, time
from pathlib import Path

DRIVE_FOLDER_ID = "16vuX49Gobe5u9KN8WrkAus2X9CmSOc8o"
ROOT = Path("/content/drive/MyDrive/Project/vps-storage")

def sha256(p): 
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda:f.read(1<<20),b''): h.update(c)
    return h.hexdigest()

def snapshot(src="/content/workspace", keep=3):
    ROOT.mkdir(parents=True, exist_ok=True)
    ts=time.strftime("%Y%m%d-%H%M%S")
    out=ROOT/f"workspace-{ts}.tar.zst"
    subprocess.run(["tar","--zstd","-cf",str(out),"-C",str(Path(src).parent),Path(src).name],check=True)
    meta={"file":out.name,"sha256":sha256(out),"bytes":out.stat().st_size,"ts":ts}
    (ROOT/"manifest.json").write_text(json.dumps(meta,indent=2))
    snaps=sorted(ROOT.glob("workspace-*.tar.zst"))
    for old in snaps[:-keep]: old.unlink()
    return meta

def restore(dest="/content"):
    meta=json.loads((ROOT/"manifest.json").read_text())
    f=ROOT/meta["file"]
    assert sha256(f)==meta["sha256"], "checksum mismatch"
    subprocess.run(["tar","--zstd","-xf",str(f),"-C",dest],check=True)
    return meta

if __name__=="__main__":
    import sys
    print(snapshot() if sys.argv[1:]==["snapshot"] else restore())
