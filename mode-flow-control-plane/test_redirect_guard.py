#!/usr/bin/env python3
"""Local synthetic worker redirect guard; no external service."""
import os, tempfile, threading, json, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
with tempfile.TemporaryDirectory() as t:
    for k in list(os.environ):
        if k.startswith("RUSAAI_"):os.environ.pop(k)
    os.environ["RUSAAI_SECRETS_FILE"]=t+"/secrets.json"
    os.environ["RUSAAI_WORKER_SECRET"]="synthetic-local-worker-secret"
    import control_plane as cp
    seen=[]
    class Dest(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_GET(self):
            seen.append(self.headers.get("X-RusaAi-Worker"))
            self.send_response(200);self.end_headers();self.wfile.write(b'{"reply":"bad"}')
    dest=ThreadingHTTPServer(("127.0.0.1",0),Dest)
    class Redirect(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_POST(self):
            self.send_response(302);self.send_header("Location",f"http://127.0.0.1:{dest.server_address[1]}/redirect");self.send_header("Content-Length","0");self.end_headers()
    src=ThreadingHTTPServer(("127.0.0.1",0),Redirect)
    plane=ThreadingHTTPServer(("127.0.0.1",0),cp.Handler)
    for srv in (dest,src,plane):threading.Thread(target=srv.serve_forever,daemon=True).start()
    def call(path,body,headers=None):
        r=urllib.request.Request(f"http://127.0.0.1:{plane.server_address[1]}"+path,data=json.dumps(body).encode(),headers={"Content-Type":"application/json",**(headers or {})})
        try:
            with urllib.request.urlopen(r,timeout=5) as response:return response.status,json.load(response)
        except urllib.error.HTTPError as e:return e.code,json.load(e)
    try:
        token=call("/api/flow/pair",{})[1]["device_token"]
        assert token
        assert call("/api/colab/register",{"endpoint":f"http://127.0.0.1:{src.server_address[1]}","epoch":1},{"X-RusaAi-Worker":os.environ["RUSAAI_WORKER_SECRET"]})[0]==200
        rc,result=call("/api/flow/chat",{"message":"fixture"},{"Authorization":"Bearer "+token})
        assert rc==502 and result["error_code"]=="worker_redirect_ditolak"
        assert not seen,"Worker secret followed redirect"
        print("PASS: worker redirect rejected and secret not forwarded")
        for bad in ("https://example.com/user","https://example.com?x=y","https://example.com/#fragment","https://user@example.com","https://example.com:99999","http://127.0.0.1.evil.com"):
            assert not cp._endpoint_aman(bad),bad
        print("PASS: malformed worker origins rejected")
        print("CONTROL PLANE GUARD 2/2 PASS")
    finally:
        for srv in (dest,src,plane):srv.shutdown();srv.server_close()
