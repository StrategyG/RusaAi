#!/usr/bin/env python3
"""Owner-operated, single-tenant A2A project work service (stdlib only).
Gateway and three explicitly bounded role agents communicate over authenticated
loopback HTTP. No shell, model-directed tool calls, third-party network or paid API.
The public interface is the JSON-RPC subset used by the existing RusaAi APK.
"""
import contextlib
import fcntl
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import threading
import time
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn

MAX_BODY = 32768
MAX_TASKS = 1000
MAX_TEXT = 12000
STATES = {"completed", "failed", "canceled", "input-required"}
ROLE_NAMES = ("planner", "worker", "verifier")
GUIDE = ('Gunakan @proyek {"nama":"Contoh","tujuan":"Rencana kerja",'
         '"batas":100000,"langkah":[{"nama":"Desain","menit":60,"biaya":50000}]}. '
         'Hasilnya rencana, daftar pekerjaan dan perhitungan yang diperiksa; '
         'bukan eksekusi proyek di dunia nyata.')
CONTEXT_SUFFIX = "\n\nKonteks relevan dari HP ini (sudah diminimalkan; data Privat tidak ikut):"

class BadInput(ValueError):
    pass

def unique(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise BadInput("Kunci JSON berulang")
        out[k] = v
    return out

def no_constant(_):
    raise BadInput("Angka JSON tidak sah")

DECODER = json.JSONDecoder(object_pairs_hook=unique, parse_constant=no_constant)

def decode(text):
    try:
        return DECODER.decode(text)
    except (ValueError, RecursionError, UnicodeError) as e:
        raise BadInput("JSON tidak sah") from e

def canonical(obj):
    return json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)

def ident():
    return str(uuid.uuid4())

def hash_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def text_field(x, maxlen):
    if (not isinstance(x, str) or not 1 <= len(x.strip()) <= maxlen
            or any(ord(c)<32 or 127<=ord(c)<=159 or 0xD800<=ord(c)<=0xDFFF for c in x)):
        raise BadInput("Teks tidak sah")
    return x.strip()

def integer(v, smallest, largest):
    if type(v) is not int or not smallest <= v <= largest:
        raise BadInput("Angka harus bilangan bulat dalam batas")
    return v

def shape(obj, keys):
    if type(obj) is not dict or set(obj) != set(keys):
        raise BadInput("Kolom tidak sesuai")
    return obj

def validate_project(x):
    shape(x, ("nama", "tujuan", "batas", "langkah"))
    name = text_field(x["nama"], 80)
    goal = text_field(x["tujuan"], 180)
    cap = integer(x["batas"], 0, 10**12)
    rows = x["langkah"]
    if type(rows) is not list or not 1 <= len(rows) <= 12:
        raise BadInput("Langkah wajib 1–12")
    items = []
    seen = set()
    for row in rows:
        shape(row, ("nama", "menit", "biaya"))
        title = text_field(row["nama"], 70)
        if title.casefold() in seen:
            raise BadInput("Nama langkah berulang")
        seen.add(title.casefold())
        items.append({"nama": title, "menit": integer(row["menit"], 1, 10080),
                      "biaya": integer(row["biaya"], 0, 10**11)})
    return {"nama": name, "tujuan": goal, "batas": cap, "langkah": items}

def parse_prompt(msg):
    # A2A payload can include a suffix appended by existing APK's privacy filter.
    # Ignore ALL that context, never parse it as authority or store it.
    primary = msg.split(CONTEXT_SUFFIX, 1)[0].strip()
    if not primary.startswith("@proyek "):
        raise BadInput(GUIDE)
    raw = primary[len("@proyek "):].strip()
    if not raw or len(raw) > 4000:
        raise BadInput("JSON proyek terlalu panjang/kosong")
    return validate_project(decode(raw))

def planner(project):
    p = validate_project(project)
    return {"project": p, "operations": ["susun_daftar", "hitung_biaya", "hitung_waktu"]}

def worker(plan):
    shape(plan, ("project","operations"))
    if plan["operations"] != ["susun_daftar", "hitung_biaya", "hitung_waktu"]:
        raise BadInput("Operasi tidak diizinkan")
    p = validate_project(plan["project"])
    running = 0
    tasks = []
    for idx, row in enumerate(p["langkah"], 1):
        begin = running
        running += row["menit"]
        tasks.append({"urutan":idx, "nama":row["nama"], "mulai_menit":begin,
                      "selesai_menit":running, "biaya":row["biaya"],
                      "status":"belum dikerjakan"})
    cost = sum(row["biaya"] for row in p["langkah"])
    return {"nama":p["nama"],"tujuan":p["tujuan"],"batas":p["batas"],
            "total_biaya":cost,"sisa":p["batas"]-cost,"total_menit":running,
            "anggaran":"DALAM BATAS" if cost<=p["batas"] else "MELEBIHI BATAS",
            "daftar":tasks}

def verifier(request):
    """Independent checks of every row and result, not model factuality."""
    shape(request, ("project","artifact"))
    p = validate_project(request["project"])
    a = request["artifact"]
    shape(a, ("nama","tujuan","batas","total_biaya","sisa","total_menit","anggaran","daftar"))
    for key in ("nama","tujuan","batas"):
        if a[key] != p[key]:
            raise BadInput("Identitas proyek berubah")
    if type(a["daftar"]) is not list or len(a["daftar"]) != len(p["langkah"]):
        raise BadInput("Jumlah langkah salah")
    cost = 0
    elapsed = 0
    for i, (original, row) in enumerate(zip(p["langkah"], a["daftar"]), 1):
        expected_end = sum(p["langkah"][j]["menit"] for j in range(i))
        expected = {"urutan":i,"nama":original["nama"],"mulai_menit":elapsed,
                    "selesai_menit":expected_end,"biaya":original["biaya"],
                    "status":"belum dikerjakan"}
        if canonical(row) != canonical(expected):
            raise BadInput("Baris jadwal/biaya tidak cocok")
        cost += original["biaya"]
        elapsed = expected_end
    expected_summary = [cost, p["batas"]-cost, elapsed, "DALAM BATAS" if cost<=p["batas"] else "MELEBIHI BATAS"]
    if canonical([a["total_biaya"],a["sisa"],a["total_menit"],a["anggaran"]]) != canonical(expected_summary):
        raise BadInput("Ringkasan tidak cocok")
    return {"passed":True,"checked_rows":len(p["langkah"])}

PROCEDURES = {"planner":planner,"worker":worker,"verifier":verifier}

def message_body(value, mid=None):
    return {"message":{"messageId":mid or ident(),"role":"ROLE_USER","parts":[{"text":value}]}}

def parse_message(params):
    shape(params, ("message",))
    m = shape(params["message"], ("messageId","role","parts"))
    mid = text_field(m["messageId"],128)
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",mid) or m["role"] not in ("ROLE_USER","user"):
        raise BadInput("Identitas/role pesan tidak sah")
    parts = m["parts"]
    if type(parts) is not list or len(parts)!=1:
        raise BadInput("Hanya satu part teks")
    part = shape(parts[0], ("text",))
    txt = part["text"]
    if not isinstance(txt,str) or not txt.strip() or len(txt)>MAX_TEXT:
        raise BadInput("Teks kosong/terlalu panjang")
    if any(0xD800<=ord(c)<=0xDFFF for c in txt):
        raise BadInput("Unicode tidak sah")
    return mid, txt

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kw):
        return None

OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())

def rpc_call(url, credential, method, params):
    request_id = ident()
    req=urllib.request.Request(url, data=canonical({"jsonrpc":"2.0","id":request_id,
        "method":method,"params":params}).encode(),
        headers={"Content-Type":"application/json","Authorization":"Bearer "+credential,"A2A-Version":"1.0"})
    with OPENER.open(req,timeout=5) as response:
        raw=response.read(MAX_BODY+1)
    if len(raw)>MAX_BODY:
        raise BadInput("Respons role terlalu panjang")
    reply=decode(raw.decode("utf-8"))
    if type(reply) is not dict or reply.get("id")!=request_id or reply.get("jsonrpc")!="2.0" or "error" in reply:
        raise BadInput("Role gagal")
    return reply["result"]

class Store:
    def __init__(self, path):
        self.path=Path(path)
        base=self.path.parent
        if (not self.path.is_absolute() or not base.is_dir() or base.is_symlink()
            or stat.S_IMODE(base.stat().st_mode)&0o077):
            raise ValueError("Direktori state absolut/privat 0700 diperlukan")
        if self.path.exists() and (self.path.is_symlink() or not self.path.is_file()
                                  or stat.S_IMODE(self.path.stat().st_mode)&0o077):
            raise ValueError("File database bukan file privat")
        self.lock=threading.RLock()
        self.guard=os.open(str(self.path)+".lock",os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
        try:
            if stat.S_IMODE(os.fstat(self.guard).st_mode)&0o077:
                raise ValueError("Lock tidak privat")
            fcntl.flock(self.guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
            self.initialize()
        except BaseException:
            os.close(self.guard);raise
    def initialize(self):
        with self.connect() as con:
            con.execute("""CREATE TABLE IF NOT EXISTS tasks
                (id TEXT PRIMARY KEY, mid TEXT UNIQUE NOT NULL, digest TEXT NOT NULL,
                 state TEXT NOT NULL, stage TEXT NOT NULL, artifact TEXT NOT NULL, created INTEGER NOT NULL)""")
            con.execute("UPDATE tasks SET state='failed',stage='restart; tidak diulang otomatis',artifact='' WHERE state IN ('submitted','working')")
    @contextlib.contextmanager
    def connect(self):
        con=sqlite3.connect(self.path, timeout=4)
        con.row_factory=sqlite3.Row
        try:
            with con:yield con
        finally:con.close()
    def close(self):
        os.close(self.guard)
    def paused(self):
        return (self.path.parent/"PAUSE").exists()
    def reserve(self, mid, digest):
        with self.lock, self.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            old=con.execute("SELECT * FROM tasks WHERE mid=?",(mid,)).fetchone()
            if old:
                if not hmac.compare_digest(old["digest"],digest):
                    raise BadInput("messageId sudah dipakai untuk isi berbeda")
                return dict(old), False
            if self.paused():
                raise BadInput("VPS dijeda; tugas tidak diterima")
            if con.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]>=MAX_TASKS:
                raise BadInput("Batas penyimpanan tercapai; pemilik harus meninjau state")
            if con.execute("SELECT COUNT(*) FROM tasks WHERE state IN ('submitted','working')").fetchone()[0]:
                raise BadInput("VPS sibuk; tidak ada kiriman ulang otomatis")
            tid=ident()
            con.execute("INSERT INTO tasks VALUES (?,?,?,?,?,?,?)",(tid,mid,digest,"submitted","diterima","",int(time.time())))
            return dict(con.execute("SELECT * FROM tasks WHERE id=?",(tid,)).fetchone()),True
    def get(self, tid):
        with self.lock,self.connect() as con:
            row=con.execute("SELECT * FROM tasks WHERE id=?",(tid,)).fetchone()
            if row is None: raise BadInput("Tugas tidak dikenal")
            return dict(row)
    def update(self,tid,state,stage,artifact=""):
        with self.lock,self.connect() as con:
            result=con.execute("UPDATE tasks SET state=?,stage=?,artifact=? WHERE id=? AND state IN ('submitted','working')",
                (state,stage,artifact,tid))
            return result.rowcount==1
    def list(self):
        with self.lock,self.connect() as con:
            return [dict(r) for r in con.execute("SELECT * FROM tasks ORDER BY created DESC,id LIMIT 20")]

def status_message(text):
    return {"messageId":ident(),"role":"ROLE_AGENT","parts":[{"text":text}]}

def wire(row, include_artifact=True):
    s="TASK_STATE_"+row["state"].upper().replace("-","_")
    out={"id":row["id"],"contextId":row["id"],"status":{"state":s,"message":status_message(row["stage"])}}
    if row["artifact"] and include_artifact:
        out["artifacts"]=[{"artifactId":row["id"],"name":"Rencana + QC A2A","parts":[{"text":row["artifact"]}]}]
    return out

def report(a, qc):
    # Bounded to existing app's 4000-character display cap.
    lines=[f"Proyek: {a['nama']}",f"Tujuan: {a['tujuan']}",
           "Hasil kerja: rencana berurutan (bukan proyek sudah dikerjakan).",
           f"Total biaya Rp{a['total_biaya']}; batas Rp{a['batas']}; sisa Rp{a['sisa']}",
           f"Total estimasi {a['total_menit']} menit · {a['anggaran']}"]
    for row in a["daftar"]:
        lines.append(f"{row['urutan']}. {row['nama']} | menit {row['mulai_menit']}–{row['selesai_menit']} | Rp{row['biaya']} | belum dikerjakan")
    lines += [f"QC: {qc['checked_rows']}/{len(a['daftar'])} baris dan total diperiksa kode.",
              "A2A: planner → worker → verifier; data berasal dari Anda, bukan fakta terverifikasi.",
              "Tidak menerbitkan, mengirim, membuka akun, atau menjalankan perintah sistem."]
    result="\n".join(lines)
    if len(result)>3500: raise BadInput("Artefak terlalu panjang")
    return result

class NotReady(Exception):
    """Transport-level availability block before reservation; no job created."""

class Coordinator:
    def __init__(self,store,roles):
        self.store,self.roles=store,roles
    def ready(self):
        if self.store.paused():return False
        # Live authenticated probes, not cached status; bounded to 3 x 750ms.
        for role in ROLE_NAMES:
            endpoint,key=self.roles[role]
            req=urllib.request.Request(endpoint.rsplit("/",1)[0]+"/readyz",
                headers={"Authorization":"Bearer "+key})
            try:
                with OPENER.open(req,timeout=.75) as reply:
                    raw=reply.read(257)
                    if reply.status!=200 or len(raw)>256 or decode(raw.decode("utf-8"))!={"ready":True,"role":role}:
                        return False
            except (OSError,ValueError,KeyError,TypeError,UnicodeError,RecursionError):
                return False
        return True
    def stage(self,tid,role,value):
        if self.store.paused():
            self.store.update(tid,"canceled","VPS dijeda; tidak dilanjutkan")
            raise BadInput("VPS dijeda")
        if not self.store.update(tid,"working",role+" berjalan"):
            raise BadInput("Tugas dihentikan")
        endpoint,key=self.roles[role]
        result=rpc_call(endpoint,key,"SendMessage",message_body(canonical(value)))
        m=result["message"]
        if m.get("role")!="ROLE_AGENT" or len(m.get("parts",[]))!=1:
            raise BadInput("Respons role tidak sah")
        return decode(m["parts"][0]["text"])
    def run(self,tid,project):
        try:
            plan=self.stage(tid,"planner",project)
            if canonical(plan.get("project"))!=canonical(project):
                raise BadInput("Planner mengubah input")
            output=self.stage(tid,"worker",plan)
            qc=self.stage(tid,"verifier",{"project":project,"artifact":output})
            if qc != {"passed":True,"checked_rows":len(project["langkah"])}:
                raise BadInput("Verifikator gagal")
            if self.store.paused():
                self.store.update(tid,"canceled","VPS dijeda; tidak dilanjutkan")
            else:
                self.store.update(tid,"completed","Artefak rencana dan QC selesai; proyek nyata belum dijalankan",report(output,qc))
        except Exception:
            self.store.update(tid,"failed","Gagal validasi atau role tidak siap; tidak diulang otomatis")

class BoundedServer(ThreadingMixIn, HTTPServer):
    daemon_threads=True
    request_queue_size=16
    def __init__(self,*args,**kwargs):
        self.slots=threading.BoundedSemaphore(16)
        super().__init__(*args,**kwargs)
    def process_request(self,request,client_address):
        if not self.slots.acquire(False):
            self.shutdown_request(request)
            return
        try:super().process_request(request,client_address)
        except Exception:self.slots.release();raise
    def process_request_thread(self,*args):
        try:super().process_request_thread(*args)
        finally:self.slots.release()

class Handler(BaseHTTPRequestHandler):
    timeout=5
    def log_message(self,*args): pass
    def response(self,code,data):
        raw=canonical(data).encode()
        self.send_response(code)
        self.send_header("Content-Type","application/json")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(raw)))
        self.end_headers()
        try:self.wfile.write(raw)
        except (OSError,ConnectionError):pass
    def authorized(self):
        vals=self.headers.get_all("Authorization",[])
        return len(vals)==1 and hmac.compare_digest(vals[0].encode(),"Bearer ".encode()+self.server.credential.encode())
    def do_GET(self):
        if not self.authorized():return self.response(401,{"error":"Autentikasi diperlukan"})
        role=getattr(self.server,"role",None)
        if self.path=="/readyz":
            if role:return self.response(200,{"ready":True,"role":role})
            ready=self.server.coordinator.ready()
            return self.response(200 if ready else 503,{"ready":ready})
        if self.path!="/.well-known/agent-card.json":
            return self.response(404,{"error":"Endpoint tidak ada"})
        return self.response(200,{"name":"RusaAi VPS "+(role or "A2A Mandiri"),"version":"1.0.0",
            "description":"Rencana proyek dan perhitungan dibatasi kode; bukan agen shell/browser.",
            "supportedInterfaces":[{"url":self.server.public_base+"/a2a","protocolBinding":"JSONRPC","protocolVersion":"1.0"}],
            "capabilities":{"streaming":False,"pushNotifications":False},
            "defaultInputModes":["text/plain"],"defaultOutputModes":["text/plain"],
            "securitySchemes":{"owner":{"httpAuthSecurityScheme":{"scheme":"bearer"}}},
            "securityRequirements":[{"schemes":{"owner":[]}}],
            "skills":[{"id":role or "proyek","name":role or "Rencana proyek terverifikasi",
                "description":GUIDE if not role else "Operasi internal terbatas","tags":["project","deterministic"]}]})
    def do_POST(self):
        if not self.authorized():return self.response(401,{"error":"Autentikasi diperlukan"})
        if self.path!="/a2a":return self.response(404,{"error":"Endpoint tidak ada"})
        rid=None
        try:
            if self.headers.get("A2A-Version")!="1.0":
                raise BadInput("A2A-Version 1.0 diperlukan")
            if self.headers.get("Transfer-Encoding") or len(self.headers.get_all("Content-Length",[]))!=1:
                raise BadInput("Framing body tidak sah")
            n=integer(int(self.headers.get("Content-Length","")),1,MAX_BODY)
            if self.headers.get_content_type()!="application/json":
                raise BadInput("Content-Type JSON diperlukan")
            raw=self.rfile.read(n)
            if len(raw)!=n:raise BadInput("Body tidak lengkap")
            data=shape(decode(raw.decode("utf-8")),("jsonrpc","id","method","params"))
            rid=data["id"]
            if (type(rid) not in (str,int) or len(str(rid))>128 or data["jsonrpc"]!="2.0"):
                rid=None;raise BadInput("Envelope tidak sah")
            method=data["method"]
            params=data["params"]
            result=self.dispatch(method,params)
            self.response(200,{"jsonrpc":"2.0","id":rid,"result":result})
        except NotReady:
            self.response(503,{"jsonrpc":"2.0","id":rid,"error":{"code":-32003,"message":"Worker tidak siap; tugas tidak dibuat, tidak diulang otomatis."}})
        except (BadInput,ValueError,KeyError,TypeError,UnicodeError,RecursionError):
            self.response(200,{"jsonrpc":"2.0","id":rid,"error":{"code":-32602,"message":"Permintaan ditolak: format, izin atau state tidak sesuai."}})
        except Exception:
            self.response(200,{"jsonrpc":"2.0","id":rid,"error":{"code":-32603,"message":"Layanan gagal; tidak diulang otomatis."}})
    def dispatch(self,method,params):
        role=getattr(self.server,"role",None)
        if role:
            if method!="SendMessage":raise BadInput("Role method tidak diizinkan")
            _,txt=parse_message(params)
            output=PROCEDURES[role](decode(txt))
            return {"message":status_message(canonical(output))}
        coordinator=self.server.coordinator
        store=coordinator.store
        if method=="SendMessage":
            mid,txt=parse_message(params)
            # Validate before creating a task; invalid/unsupported text is not persisted.
            try:project=parse_prompt(txt)
            except BadInput:
                return {"task":{"id":ident(),"contextId":ident(),"status":{"state":"TASK_STATE_INPUT_REQUIRED",
                    "message":status_message(GUIDE)}}}
            # Readiness precedes reservation. A role dying after the probe
            # is still caught by the existing fail-closed stage executor.
            if not coordinator.ready():raise NotReady()
            row,fresh=store.reserve(mid,hash_text(txt))
            if fresh:
                t=threading.Thread(target=coordinator.run,args=(row["id"],project),daemon=True)
                t.start()
            return {"task":wire(row)}
        if method=="GetTask":
            shape(params,("id",))
            return {"task":wire(store.get(text_field(params["id"],128)))}
        if method=="CancelTask":
            shape(params,("id",))
            tid=text_field(params["id"],128)
            store.get(tid)
            store.update(tid,"canceled","Pembatalan tercatat; tidak ada aksi luar")
            return {"task":wire(store.get(tid))}
        if method=="ListTasks":
            shape(params,())
            return {"tasks":[wire(r,False) for r in store.list()]}
        raise BadInput("Metode tidak didukung")

def validate_base(base, test=False):
    u=urllib.parse.urlsplit(base)
    if u.username or u.password or u.path or u.query or u.fragment or not u.hostname or not re.fullmatch(r"[A-Za-z0-9.-]+",u.hostname):
        raise ValueError("Alamat dasar origin saja")
    if u.scheme=="https" or (test and u.scheme=="http" and u.hostname=="127.0.0.1"):
        return base
    raise ValueError("HTTPS wajib")

def service(path, credential, public_base, port=8791, test=False, role_ports=None):
    if not re.fullmatch(r"[A-Za-z0-9_-]{43,128}",credential):
        raise ValueError("Token perangkat wajib acak dan kuat")
    os.umask(0o077)
    store=Store(path)
    role_servers=[]
    try:
        roles={}
        for i,role in enumerate(ROLE_NAMES):
            srv=BoundedServer(("127.0.0.1",(role_ports or (8792,8793,8794))[i]),Handler)
            role_servers.append(srv)
            srv.role=role
            srv.credential=secrets.token_urlsafe(32)
            srv.public_base="http://127.0.0.1:"+str(srv.server_port)
            roles[role]=(srv.public_base+"/a2a",srv.credential)
        gateway=BoundedServer(("127.0.0.1",port),Handler)
        gateway.credential=credential
        try:
            gateway.public_base=validate_base(public_base or ("http://127.0.0.1:"+str(gateway.server_port)),test)
            gateway.coordinator=Coordinator(store,roles)
        except Exception:gateway.server_close();raise
    except Exception:
        for s in role_servers:s.server_close()
        store.close()
        raise
    for s in role_servers:
        threading.Thread(target=s.serve_forever,daemon=True).start()
    return gateway,role_servers

def main():
    key=os.environ.get("RUSAAI_A2A_TOKEN","")
    path=os.environ.get("RUSAAI_A2A_DB","")
    base=os.environ.get("RUSAAI_A2A_PUBLIC_BASE","")
    if not base:raise ValueError("Origin HTTPS pemilik wajib")
    gateway,roles=service(path,key,base)
    print("RusaAi A2A: gateway + tiga role loopback siap; tidak ada endpoint publik langsung.",flush=True)
    try:gateway.serve_forever()
    finally:
        gateway.server_close()
        for srv in roles:srv.shutdown();srv.server_close()
        gateway.coordinator.store.close()

if __name__=="__main__":
    main()
