#!/usr/bin/env python3
"""Compile the same pure Logic source as run-jvm.sh, then run real A2A client."""
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import threading
import rusa_vps_a2a as a
ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/"android-ondevice/app/src/main/java/id/rusaai/ondevice"
def main():
    with tempfile.TemporaryDirectory() as d:
        out=Path(d)
        src=(APP/"MainActivity.java").read_text()
        imports="\n".join(x for x in src.splitlines() if x.startswith(("import java.","import javax.")))
        (out/"Logic.java").write_text("package id.rusaai.ondevice;\n"+imports+"\n"+src[src.index("class Logic {"):])
        java_home=os.environ.get("JAVA_HOME")
        javac=str(Path(java_home)/"bin/javac") if java_home else "javac"
        java=str(Path(java_home)/"bin/java") if java_home else "java"
        subprocess.run([javac,"-encoding","UTF-8","-d",d,str(out/"Logic.java"),
            *[str(p) for p in sorted(APP.glob("*.java")) if p.name!="MainActivity.java"],str(ROOT/"vps-a2a/A2aVpsClientIT.java")],check=True,timeout=180)
        key=secrets.token_urlsafe(32)
        gw,roles=a.service(str(out/"tasks.db"),key,None,port=0,test=True,role_ports=(0,0,0))
        t=threading.Thread(target=gw.serve_forever,daemon=True);t.start()
        try:
            env=dict(os.environ,RUSAAI_TEST_BASE=gw.public_base,RUSAAI_TEST_TOKEN=key)
            subprocess.run([java,"-cp",d,"id.rusaai.ondevice.A2aVpsClientIT"],env=env,check=True,timeout=60)
            check=gw.coordinator.store.list()
            assert len(check)==1 and check[0]["state"]=="completed"
            print("PASS no extra persisted task from replay, invalid, killed or cross-origin requests")
        finally:
            gw.shutdown();gw.server_close()
            for role in roles:role.shutdown();role.server_close()
            gw.coordinator.store.close()
if __name__=="__main__":main()
