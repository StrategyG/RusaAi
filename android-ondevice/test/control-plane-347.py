#!/usr/bin/env python3
"""Integration of the exact repository control plane 1.10 against a synthetic worker.
No deployment, Google account, external traffic, or real secrets."""
import argparse, hashlib, importlib.util, json, os, pathlib, tempfile, threading, time
import urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
count=0
def ok(condition,label):
    global count
    if not condition:raise AssertionError(label)
    count+=1;print("PASS:",label)
class Worker(BaseHTTPRequestHandler):
    seen=0;last_auth="";last_message=""
    def log_message(self,*a):pass
    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers.get("Content-Length","0"))) or b"{}")
        Worker.seen+=1;Worker.last_auth=self.headers.get("X-RusaAi-Worker");Worker.last_message=data.get("message","")
        body=json.dumps({"reply":"WORKER_FIXTURE_OK"}).encode()
        self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
def request(base,path,data=None,token=None,headers=None):
    h={"Accept":"application/json","Content-Type":"application/json"}
    if token:h["Authorization"]="Bearer "+token
    if headers:h.update(headers)
    req=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers=h)
    try:
        with urllib.request.urlopen(req,timeout=10) as r:return r.status,json.loads(r.read())
    except urllib.error.HTTPError as e:return e.code,json.loads(e.read())
def main(path,version):
    secret="synthetic-worker-secret-for-isolated-347"
    with tempfile.TemporaryDirectory() as tmp:
        for k in list(os.environ):
            if k.startswith("RUSAAI_"):os.environ.pop(k)
        os.environ.update(RUSAAI_SECRETS_FILE=str(pathlib.Path(tmp)/"secrets.json"),
            RUSAAI_WORKER_SECRET=secret,RUSAAI_NOTEBOOK_URL="https://colab.research.google.com/drive/synthetic",
            RUSAAI_RESET_SECRET="synthetic-reset-only-347")
        spec=importlib.util.spec_from_file_location("cp347",path);cp=importlib.util.module_from_spec(spec);spec.loader.exec_module(cp)
        cp._load_secrets_file();cp.SETUP_REQUIRED=False
        worker=ThreadingHTTPServer(("127.0.0.1",0),Worker);server=ThreadingHTTPServer(("127.0.0.1",0),cp.Handler)
        for srv in (worker,server):threading.Thread(target=srv.serve_forever,daemon=True).start()
        b=f"http://127.0.0.1:{server.server_address[1]}";w=f"http://127.0.0.1:{worker.server_address[1]}"
        try:
            rc,p=request(b,"/health");ok(rc==200 and p.get("versi")==version,"control plane actual "+version+" code")
            ok(request(b,"/api/flow/status")[0]==401,"unauthenticated status rejected")
            rc,p=request(b,"/api/flow/pair",{});token=p["device_token"]
            ok(rc==200 and len(token)>=32 and p["pairing_code"].isdigit() and p["berlaku_detik"]==300,"first credential and 300s pair code")
            disk=pathlib.Path(tmp,"secrets.json").read_text()
            ok(token not in disk and hashlib.sha256(token.encode()).hexdigest() in disk,"device hash only on isolated disk")
            ok(request(b,"/api/flow/pair",{})[0]==401,"second device without token rejected")
            rc,p=request(b,"/api/flow/pair",{},token);code=p["pairing_code"]
            ok(rc==200 and "device_token" not in p,"same bound token re-pair response omits token")
            ok(request(b,"/api/flow/status",token=token)[1]["state"]=="tidur","authenticated sleeping state")
            ok(request(b,"/api/colab/pair",{"code":"wrong"})[0]==401,"wrong code rejected")
            rc,p=request(b,"/api/colab/pair",{"code":code})
            ok(rc==200 and p["worker_secret"]==secret,"one-time pair exchange in fixture")
            ok(request(b,"/api/colab/pair",{"code":code})[0]==401,"code reuse rejected")
            ok(request(b,"/api/colab/register",{"endpoint":w,"epoch":1})[0]==401,"wrong worker auth rejected")
            rc,_=request(b,"/api/colab/register",{"endpoint":w,"epoch":1},headers={"X-RusaAi-Worker":secret})
            ok(rc==200,"worker register via synthetic credential")
            rc,p=request(b,"/api/flow/status",token=token)
            ok(rc==200 and p["state"]=="online" and p["heartbeat_age_s"]<45,"authenticated ONLINE heartbeat")
            rc,p=request(b,"/api/flow/chat",{"message":"QC_ACTUAL_CP_347"},token)
            ok(rc==200 and p["reply"]=="WORKER_FIXTURE_OK" and Worker.seen==1 and Worker.last_auth==secret and Worker.last_message=="QC_ACTUAL_CP_347","actual server proxy to local worker (one request)")
            ok(request(b,"/api/flow/chat",{"message":"x"*16001},token)[0]==400,"actual message bound 16000")
            rc,p=request(b,"/api/flow/projects",{"projects":[{"id":1,"nama":"Fixture","catatan":"Catatan","updated_at":"2026-12-29"}]},token)
            ok(rc==200 and p["count"]==1,"project POST actual server")
            rc,p=request(b,"/api/flow/projects",token=token)
            ok(rc==200 and p["projects"]==[{"nama":"Fixture","catatan":"Catatan"}],"v1.10 returns only name and note; client compatibility needed")
            with cp._lock:cp._state["last_heartbeat"]=time.time()-60
            ok(request(b,"/api/flow/status",token=token)[1]["state"]=="tidur","expired heartbeat sleeping")
            rc,p=request(b,"/api/flow/chat",{"message":"x"},token)
            ok(rc==503 and Worker.seen==1,"sleep returns 503 and no worker call")
            ok(request(b,"/api/flow/wake",{},token)[1]["action"]=="open_notebook","wake returns manual notebook action")
            ok(request(b,"/api/flow/reset-binding",{})[0]==401,"reset denied without owner secret")
            rc,p=request(b,"/api/flow/reset-binding",{},headers={"X-RusaAi-Reset":"synthetic-reset-only-347"})
            ok(rc==200 and p["bound"] is False,"owner reset isolated test only")
            ok(request(b,"/api/flow/status",token=token)[0]==401,"old binding rejected after reset")
            print(f"REAL CONTROL PLANE CONTRACT {count}/{count} PASS (loopback worker, no Colab live)")
        finally:
            server.shutdown();worker.shutdown();server.server_close();worker.server_close()
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("control_plane",type=pathlib.Path);p.add_argument("--version",default="1.10");a=p.parse_args();main(a.control_plane,a.version)
