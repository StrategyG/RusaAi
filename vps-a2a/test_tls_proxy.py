#!/usr/bin/env python3
"""Real Caddy TLS + configured peer ACL over loopback; simulated VPN peer only.
Uses actual server process and forced restart; no public endpoint/cloud provider.
"""
import http.client
import json
import os
from pathlib import Path
import secrets
import ssl
import subprocess
import sys
import tempfile
import time
import uuid
import rusa_vps_a2a as a

ROOT=Path(__file__).resolve().parent
CADDY=os.environ.get("CADDY_BIN","caddy")
PORT=19443
ORIGIN=f"https://localhost:{PORT}"
def main():
    n=0
    def check(ok,label):
        nonlocal n
        if not ok:raise AssertionError(label)
        n+=1;print("PASS TLS",label,flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);key=secrets.token_urlsafe(32)
        env=dict(os.environ,RUSAAI_DOMAIN="rusa.example.org",RUSAAI_A2A_VPN_IP="127.0.0.2",
                 XDG_DATA_HOME=str(d/"data"),XDG_CONFIG_HOME=str(d/"config"),
                 RUSAAI_A2A_DB=str(d/"tasks.db"),RUSAAI_A2A_TOKEN=key,RUSAAI_A2A_PUBLIC_BASE=ORIGIN)
        # Validate the exact shipped production Caddyfile with synthetic owner domain.
        subprocess.run([CADDY,"adapt","--config",str(ROOT/"Caddyfile"),"--adapter","caddyfile","--validate"],
                       env=env,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=15)
        check(True,"shipped Caddyfile adapt and validate")
        prod=(ROOT/"Caddyfile").read_text()
        # Test-only origin, bind address, no redirects or OS trust install.
        config=prod.replace("admin off","admin off\n\tauto_https disable_redirects\n\tskip_install_trust",1)
        config=config.replace("{\u0024RUSAAI_DOMAIN} {",ORIGIN+" {\n\tbind 127.0.0.1\n\ttls internal",1)
        conf=d/"Caddyfile";conf.write_text(config)
        def backend():
            return subprocess.Popen([sys.executable,str(ROOT/"rusa_vps_a2a.py")],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        def stop(proc):
            if proc.poll() is None:proc.terminate()
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=10)
        b=backend();c=subprocess.Popen([CADDY,"run","--config",str(conf),"--adapter","caddyfile"],
                         env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        try:
            ca=d/"data/caddy/pki/authorities/local/root.crt"
            end=time.monotonic()+20
            while time.monotonic()<end and not ca.exists():
                if c.poll() is not None:raise RuntimeError("Caddy failed: "+c.stderr.read().decode()[-2000:])
                time.sleep(.2)
            trust=ssl.create_default_context(cafile=str(ca))
            def request(path,method="GET",obj=None,credential=key,peer="127.0.0.2",context=trust,host="localhost"):
                conn=http.client.HTTPSConnection(host,PORT,context=context,source_address=(peer,0),timeout=6)
                try:
                    headers={"A2A-Version":"1.0","Content-Type":"application/json"}
                    if credential:headers["Authorization"]="Bearer "+credential
                    conn.request(method,path,None if obj is None else a.canonical(obj),headers)
                    reply=conn.getresponse();raw=reply.read()
                    return reply.status, json.loads(raw) if reply.getheader("Content-Type","").startswith("application/json") else raw.decode()
                finally:conn.close()
            end=time.monotonic()+20
            while True:
                try:
                    status,card=request("/.well-known/agent-card.json")
                    if status==200:break
                except (OSError, ssl.SSLError):pass
                if b.poll() is not None:raise RuntimeError("backend failed")
                if time.monotonic()>end:raise AssertionError("TLS service not ready")
                time.sleep(.25)
            check(card["supportedInterfaces"][0]["url"]==ORIGIN+"/a2a","trusted TLS card advertises exact HTTPS origin")
            try:request("/.well-known/agent-card.json",context=ssl.create_default_context())
            except ssl.SSLCertVerificationError:check(True,"untrusted CA rejected")
            else:raise AssertionError("untrusted CA accepted")
            try:request("/.well-known/agent-card.json",host="127.0.0.1")
            except ssl.SSLError:check(True,"wrong hostname/SNI rejected")
            else:raise AssertionError("hostname mismatch accepted")
            check(request("/.well-known/agent-card.json",peer="127.0.0.1")[0]==404,"wrong peer blocked even with valid token")
            check(request("/.well-known/agent-card.json",credential="wrong")[0]==401,"owner peer bad token denied")
            check(request("/.well-known/agent-card.json",credential=None)[0]==401,"owner peer missing token denied")
            check(request("/health")[0]==404,"unlisted path blocked by proxy")
            check(request("/readyz")== (200,{"ready":True}),"authorized peer readiness")
            check(request("/readyz",peer="127.0.0.1")[0]==404,"readiness peer ACL")
            check(request("/readyz",credential=None)[0]==401,"readiness authentication")
            def rpc(method,params,peer="127.0.0.2"):
                rid=str(uuid.uuid4());code,data=request("/a2a","POST",{"jsonrpc":"2.0","id":rid,"method":method,"params":params},peer=peer)
                if code!=200:return code,data
                assert data.get("id")==rid and "error" not in data
                return code,data["result"]
            p={"nama":"QC TLS","tujuan":"Uji HTTPS","batas":100000,"langkah":[{"nama":"Desain","menit":60,"biaya":50000},{"nama":"Uji","menit":30,"biaya":20000}]}
            mid=a.ident()
            body=a.message_body("@proyek "+a.canonical(p),mid)
            check(rpc("SendMessage",body,"127.0.0.1")[0]==404,"wrong peer task blocked")
            code,res=rpc("SendMessage",body);tid=res["task"]["id"]
            end=time.monotonic()+12
            while True:
                code,res=rpc("GetTask",{"id":tid});task=res["task"]
                if task["status"]["state"]=="TASK_STATE_COMPLETED":break
                if time.monotonic()>end:raise AssertionError("TLS actual task not completed")
                time.sleep(.1)
            text=task["artifacts"][0]["parts"][0]["text"]
            check("Rp70000" in text and "QC: 2/2" in text,"actual TLS task and three-role results")
            check(len(rpc("ListTasks",{})[1]["tasks"])==1,"only authorized task persisted")
            stop(b)
            # Reverse proxy decays to failure while the real backend is stopped.
            check(request("/.well-known/agent-card.json")[0]==502,"backend offline fails closed")
            b=backend()
            end=time.monotonic()+20
            while time.monotonic()<end:
                code,res=rpc("GetTask",{"id":tid})
                if code==200:break
                time.sleep(.25)
            check(code==200 and res["task"]["status"]["state"]=="TASK_STATE_COMPLETED","result recovered after OS process restart")
            check(rpc("SendMessage",body)[1]["task"]["id"]==tid and len(rpc("ListTasks",{})[1]["tasks"])==1,"idempotency survives actual process restart")
        finally:stop(b);stop(c)
    print(f"VPS CADDY TLS {n}/{n} PASS (local CA/loopback simulated peer; no live VPN/public TLS)",flush=True)
if __name__=="__main__":main()
