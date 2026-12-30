"""Disposable loopback Android Flow API fixture; no external traffic/model."""
import argparse, json, threading, hashlib, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN="fixture-347-device-token-synthetic"
CODE="347123"
state={"runtime":"colab","state":"sleeping","pair":0,"status":0,"chat":0,"auth_errors":0,"health_auth":0,"force_503":False}
lock=threading.Lock()
# Test-only, single status hold: force the visible busy state without
# delaying normal calls or repeating any pairing/chat request.
hold_next_status=False
release_status=threading.Event()

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,code,body):
        raw=json.dumps(body,ensure_ascii=False).encode()
        self.send_response(code);self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
    def authorized(self):
        if self.headers.get("Authorization")=="Bearer "+TOKEN:return True
        with lock:state["auth_errors"]+=1
        self.reply(401,{"error":"fixture unauthorized"});return False
    def do_GET(self):
        if self.path=="/health":
            if self.headers.get("Authorization"):
                with lock:state["health_auth"]+=1
            self.reply(200,{"ok":True});return
        if self.path=="/test/stats":
            with lock:data=dict(state)
            self.reply(200,data);return
        if self.path=="/api/flow/status":
            if not self.authorized():return
            global hold_next_status
            with lock:
                state["status"]+=1;v=state["state"]
                held=hold_next_status
                hold_next_status=False
                if held:state["status_held"]=True
            if held:
                # Stream a bounded amount of valid JSON whitespace while
                # the emulator inspects its UI, then the actual status.
                # Each socket read stays below the app's normal timeout;
                # never change production read timeouts to satisfy the test.
                raw=json.dumps({"state":v,"runtime":state["runtime"]}).encode()
                padding=60;sent=0
                try:
                    self.send_response(200);self.send_header("Content-Type","application/json")
                    self.send_header("Content-Length",str(padding+len(raw)));self.end_headers()
                    deadline=time.monotonic()+padding
                    while sent<padding and time.monotonic()<deadline and not release_status.is_set():
                        self.wfile.write(b" ");self.wfile.flush();sent+=1
                        release_status.wait(timeout=1)
                    if release_status.is_set():
                        self.wfile.write(b" "*(padding-sent)+raw);self.wfile.flush()
                    else:
                        # Truncated response is a deliberate failure if the
                        # test never releases; no false successful status.
                        self.close_connection=True
                finally:
                    with lock:state["status_held"]=False
                return
            self.reply(200,{"state":v,"runtime":state["runtime"]});return
        self.reply(404,{"error":"unknown"})
    def do_POST(self):
        length=int(self.headers.get("Content-Length","0"))
        if length>1000000:self.reply(413,{"error":"large"});return
        try:data=json.loads(self.rfile.read(length) or b"{}")
        except Exception:self.reply(400,{"error":"bad json"});return
        if self.path=="/test/state":
            if data.get("state") not in ("online","sleeping"):self.reply(400,{"error":"bad state"});return
            with lock:state["state"]=data["state"]
            self.reply(200,{"ok":True});return
        if self.path=="/test/hold-next-status":
            global hold_next_status
            with lock:
                if hold_next_status or state.get("status_held",False):
                    self.reply(409,{"error":"already held"});return
                release_status.clear();hold_next_status=True
            self.reply(200,{"ok":True});return
        if self.path=="/test/release-status":
            release_status.set()
            self.reply(200,{"ok":True});return
        if self.path=="/test/next-503":
            with lock:state["force_503"]=True
            self.reply(200,{"ok":True});return
        if self.path=="/api/flow/pair":
            with lock:bound=state["pair"]>0
            if bound and not self.authorized():return
            with lock:state["pair"]+=1;state["state"]="sleeping"
            body={"pairing_code":CODE,"berlaku_detik":300,"persistensi":"tersimpan","runtime":state["runtime"]}
            if not bound:body["device_token"]=TOKEN
            self.reply(200,body);return
        if self.path=="/api/flow/chat":
            if not self.authorized():return
            with lock:
                state["chat"]+=1
                if state["force_503"]:
                    state["force_503"]=False
                    state["state"]="sleeping"
                v=state["state"]
            if v!="online":self.reply(503,{"state":"sleeping"});return
            message=data.get("message")
            analysis=isinstance(message,str) and message.startswith("[Analisis terstruktur 3.54]\n") and "@analisis QC_FLOW_347_SYNTHETIC" in message
            holistic=isinstance(message,str) and message.startswith("[Analisis holistik 3.55]\n") and "@holistik QC_FLOW_347_SYNTHETIC" in message
            if not isinstance(message,str) or not (message.startswith("QC_FLOW_347_SYNTHETIC") or analysis or holistic):
                self.reply(400,{"error":"unexpected payload"});return
            with lock:state["last_sha"]=hashlib.sha256(message.encode()).hexdigest()
            answer="TUJUAN: tujuan uji\nDATA: data sintetis\nASUMSI: belum diketahui\nOPSI: dua pilihan\nRISIKO: simulasi\nUJI: periksa bukti\nKESIMPULAN: belum diverifikasi" if analysis else "FLOW_FIXTURE_OK"
            if holistic:answer="TUJUAN: tujuan\nDATA: data sintetis\nFAKTOR: faktor\nHUBUNGAN: hubungan\nHIPOTESIS: dugaan\nSKENARIO: skenario\nRISIKO: risiko\nUJI: tes\nKESIMPULAN: sementara"
            self.reply(200,{"reply":answer});return
        if self.path=="/api/flow/wake":
            if not self.authorized():return
            self.reply(200,{"action":"notebook","notebook_url":"https://colab.research.google.com/drive/fixture"});return
        self.reply(404,{"error":"unknown"})
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--port",type=int,default=8765);p.add_argument("--vps",action="store_true");a=p.parse_args()
    if a.vps:state["runtime"]="vps"
    ThreadingHTTPServer(("127.0.0.1",a.port),Handler).serve_forever()
