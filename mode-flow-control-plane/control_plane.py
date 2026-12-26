#!/usr/bin/env python3
"""RusaAi Mode Flow — control plane (selalu hidup: Serv00/SnapDeploy/VPS).

Alur:
  Device --kode Authenticator (TOTP)--> control plane --> token sesi singkat
  Colab cell (sekali Run sesudah login Google oleh user) --register+heartbeat-->
      control plane (alamat tunnel backend RusaAi di Colab)
  Device <--SSE real-time-- status Mode Flow (online/tidur) dari control plane
  Device --chat--> control plane --proxy--> backend Colab

Proses Colab tidak pernah ditampilkan ke device. Control plane tidak
menyimpan kata sandi Google dan tidak bisa menyalakan runtime Colab gratis
secara diam-diam (tidak ada API resmi); bila heartbeat berhenti, status
menjadi "tidur" dan device menawarkan tombol bangunkan (buka notebook).

Env wajib:
  RUSAAI_TOTP_SECRET_BASE32   secret Authenticator RusaAi (satu pengguna)
  RUSAAI_SESSION_SECRET       kunci HMAC token sesi device
  RUSAAI_WORKER_SECRET        kunci bersama cell Colab <-> control plane
Env opsional:
  RUSAAI_NOTEBOOK_URL         URL notebook Colab untuk tombol bangunkan
  PORT                        default 8787
Hanya pustaka standar Python.
"""
import base64, hashlib, hmac, json, os, secrets, struct, threading, time
import urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HEARTBEAT_TTL = 45          # detik; heartbeat Colab tiap 15 detik
SESSION_TTL = 12 * 3600     # token sesi device 12 jam
_used_totp_steps = set()    # anti-replay kode yang sama
_lock = threading.Lock()
_state = {"endpoint": None, "epoch": None, "last_heartbeat": 0.0, "meta": {}}
_subscribers = []           # antrean SSE device


# ---------- TOTP (RFC 6238) ----------
def totp_code(secret_b32: str, at: float | None = None, digits: int = 6) -> str:
    key = base64.b32decode(secret_b32.strip().upper().replace(" ", ""))
    counter = int((at if at is not None else time.time()) // 30)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(value % (10 ** digits)).zfill(digits)


def verify_totp(secret_b32: str, code: str) -> bool:
    code = (code or "").strip()
    if len(code) != 6 or not code.isdigit():
        return False
    now = time.time()
    for drift in (-30, 0, 30):
        step = int((now + drift) // 30)
        if hmac.compare_digest(totp_code(secret_b32, now + drift), code):
            with _lock:
                if step in _used_totp_steps:
                    return False          # kode yang sama tidak bisa dipakai ulang
                _used_totp_steps.add(step)
                _used_totp_steps.difference_update(
                    {s for s in _used_totp_steps if s < step - 2})
            return True
    return False


# ---------- token sesi device (HMAC, tanpa database) ----------
def make_session(secret: str) -> str:
    exp = int(time.time()) + SESSION_TTL
    body = base64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).decode()
    sig = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def verify_session(secret: str, token: str) -> bool:
    try:
        body, sig = (token or "").split(".", 1)
        expected = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, sig):
            return False
        return json.loads(base64.urlsafe_b64decode(body))["exp"] > time.time()
    except Exception:
        return False



# ---------- setup satu-kali (provisioning env rahasia) ----------
# Token setup hanya ada di mesin pemilik; kode ini hanya menyimpan hash-nya.
# Endpoint menerima file env lewat HTTPS, menyimpan ke disk container
# (chmod 600), lalu mati permanen begitu setup selesai.
SETUP_TOKEN_SHA256 = "ee824a3683beaabd582da846dc60a6774b9a0b1862039f77d5820efe7444c71c"
SECRETS_FILE = os.environ.get("RUSAAI_SECRETS_FILE", "/app/.rusaai-secrets.json")
_SETUP_KEYS = ("RUSAAI_TOTP_SECRET_BASE32", "RUSAAI_SESSION_SECRET",
               "RUSAAI_RECOVERY_HASHES")
_setup_attempts = [0]
_pairing = {'code': None, 'exp': 0.0, 'attempts': 0}

def _load_secrets_file() -> None:
    try:
        data = json.load(open(SECRETS_FILE))
    except Exception:
        return
    for k in _SETUP_KEYS:
        if data.get(k) and not os.environ.get(k):
            os.environ[k] = data[k]

# ---------- status Mode Flow ----------
def flow_status() -> dict:
    online = bool(_state["endpoint"]) and (time.time() - _state["last_heartbeat"] < HEARTBEAT_TTL)
    return {
        "mode": "flow",
        "state": "online" if online else "tidur",
        "epoch": _state["epoch"] if online else None,
        "heartbeat_age_s": round(time.time() - _state["last_heartbeat"], 1)
                           if _state["last_heartbeat"] else None,
        "notebook_url": None if online else os.environ.get("RUSAAI_NOTEBOOK_URL"),
    }


def broadcast(event: dict) -> None:
    with _lock:
        subs = list(_subscribers)
    for q in subs:
        q.append(event)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # jangan bocorkan kode/token ke log
        pass

    def _json(self, code: int, obj: dict) -> None:
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _body(self) -> dict:
        try:
            return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except Exception:
            return {}

    def _device_ok(self) -> bool:
        auth = self.headers.get("Authorization", "")
        token = auth[7:] if auth.startswith("Bearer ") else ""
        if not token and "token=" in self.path:      # EventSource tak bisa header
            token = self.path.split("token=", 1)[1].split("&")[0]
        return verify_session(os.environ["RUSAAI_SESSION_SECRET"], token)

    def _worker_ok(self) -> bool:
        if SETUP_REQUIRED:
            return False
        return hmac.compare_digest(
            self.headers.get("X-RusaAi-Worker", ""), os.environ["RUSAAI_WORKER_SECRET"])

    def do_POST(self):
        if self.path == "/api/login":                      # device: kode Authenticator
            if SETUP_REQUIRED:
                return self._json(503, {"error": "control plane belum selesai dipasang (env rahasia belum lengkap)"})
            if verify_totp(os.environ["RUSAAI_TOTP_SECRET_BASE32"], self._body().get("code", "")):
                self._json(200, {"token": make_session(os.environ["RUSAAI_SESSION_SECRET"]),
                                 "flow": flow_status()})
            else:
                self._json(401, {"error": "kode Authenticator salah atau sudah dipakai"})
        elif self.path == "/setup/env":
            if not SETUP_REQUIRED:
                return self._json(410, {"error": "setup sudah selesai, endpoint mati"})
            _setup_attempts[0] += 1
            if _setup_attempts[0] > 5:
                return self._json(429, {"error": "terlalu banyak percobaan setup"})
            token = self.headers.get("X-Setup-Token", "")
            if not hmac.compare_digest(
                    hashlib.sha256(token.encode()).hexdigest(), SETUP_TOKEN_SHA256):
                return self._json(401, {"error": "token setup salah"})
            raw = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
            found = {}
            for line in raw.splitlines():
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    if k.strip() in _SETUP_KEYS and v.strip():
                        found[k.strip()] = v.strip().strip('"').strip("'")
            if "RUSAAI_TOTP_SECRET_BASE32" not in found or \
               "RUSAAI_SESSION_SECRET" not in found:
                return self._json(400, {"error": "env tidak lengkap",
                                        "ditemukan": sorted(found)})
            with open(SECRETS_FILE, "w") as f:
                json.dump(found, f)
            os.chmod(SECRETS_FILE, 0o600)
            for k, v in found.items():
                os.environ[k] = v
            globals()["SETUP_REQUIRED"] = False
            self._json(200, {"ok": True, "setup_required": False,
                             "terpasang": sorted(found)})
        elif self.path in ("/api/colab/register", "/api/colab/heartbeat"):
            if not self._worker_ok():
                return self._json(401, {"error": "worker secret salah"})
            body = self._body()
            was_online = flow_status()["state"] == "online"
            with _lock:
                if body.get("endpoint"):
                    _state["endpoint"] = body["endpoint"].rstrip("/")
                if body.get("epoch") is not None:
                    _state["epoch"] = body["epoch"]
                _state["meta"] = body.get("meta", _state["meta"])
                _state["last_heartbeat"] = time.time()
            if not was_online:
                broadcast({"type": "flow", **flow_status()})
            self._json(200, {"ok": True})
        elif self.path == "/api/flow/pair":                # device: buat kode pairing
            if not self._device_ok():
                return self._json(401, {"error": "sesi tidak sah"})
            code = str(secrets.randbelow(1000000)).zfill(6)
            with _lock:
                _pairing.update(code=code, exp=time.time() + 600, attempts=0)
            self._json(200, {"pairing_code": code, "berlaku_detik": 600})
        elif self.path == "/api/colab/pair":               # cell Colab: tukar kode
            body = self._body()
            with _lock:
                _pairing["attempts"] += 1
                ok = (_pairing["code"] and _pairing["attempts"] <= 5
                      and time.time() < _pairing["exp"]
                      and hmac.compare_digest(str(body.get("code", "")), _pairing["code"]))
                if ok:
                    _pairing["code"] = None                # sekali pakai
            if not ok:
                return self._json(401, {"error": "kode pairing salah/kedaluwarsa"})
            self._json(200, {"worker_secret": os.environ["RUSAAI_WORKER_SECRET"]})
        elif self.path == "/api/flow/wake":                # device: bangunkan Mode Flow
            if not self._device_ok():
                return self._json(401, {"error": "sesi tidak sah"})
            st = flow_status()
            if st["state"] == "online":
                self._json(200, {"action": "ready", **st})
            else:
                # Colab gratis tidak bisa dinyalakan diam-diam dari server.
                self._json(200, {"action": "open_notebook", **st})
        elif self.path == "/api/flow/chat":                # device -> proxy -> Colab
            if not self._device_ok():
                return self._json(401, {"error": "sesi tidak sah"})
            if flow_status()["state"] != "online":
                return self._json(503, {"error": "Mode Flow tidur", **flow_status()})
            req = urllib.request.Request(
                _state["endpoint"] + "/chat",
                data=json.dumps(self._body()).encode(),
                headers={"Content-Type": "application/json",
                         "X-RusaAi-Worker": os.environ["RUSAAI_WORKER_SECRET"]})
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    self._json(200, json.loads(r.read() or b"{}"))
            except Exception as e:
                self._json(502, {"error": f"backend Colab tidak menjawab: {e}"})
        else:
            self._json(404, {"error": "tidak ditemukan"})

    def do_GET(self):
        if self.path == "/health":
            self._json(200, {"ok": True, "setup_required": SETUP_REQUIRED,
                             "flow": flow_status()["state"]})
        elif self.path == "/api/flow/status":
            if not self._device_ok():
                return self._json(401, {"error": "sesi tidak sah"})
            self._json(200, flow_status())
        elif self.path.startswith("/api/flow/events"):              # SSE real-time ke device
            if not self._device_ok():
                return self._json(401, {"error": "sesi tidak sah"})
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            queue: list = []
            with _lock:
                _subscribers.append(queue)
            try:
                last = None
                while True:
                    st = flow_status()
                    if st["state"] != last:                # kirim saat berubah saja
                        last = st["state"]
                        self.wfile.write(f"data: {json.dumps({'type':'flow', **st})}\n\n".encode())
                        self.wfile.flush()
                    while queue:
                        ev = queue.pop(0)
                        self.wfile.write(f"data: {json.dumps(ev)}\n\n".encode())
                        self.wfile.flush()
                    time.sleep(1)
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                with _lock:
                    if queue in _subscribers:
                        _subscribers.remove(queue)
        elif self.path in ("/", "/index.html"):
            page = os.path.join(os.path.dirname(os.path.abspath(__file__)), "device.html")
            try:
                data = open(page, "rb").read()
            except OSError:
                return self._json(404, {"error": "device.html tidak ada"})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self._json(404, {"error": "tidak ditemukan"})


SETUP_REQUIRED = False

def serve(port: int | None = None) -> ThreadingHTTPServer:
    global SETUP_REQUIRED
    _load_secrets_file()
    missing = [n for n in ("RUSAAI_TOTP_SECRET_BASE32", "RUSAAI_SESSION_SECRET",
                           "RUSAAI_WORKER_SECRET") if not os.environ.get(n)]
    SETUP_REQUIRED = bool(missing)
    if missing:
        print(f"MODE SETUP: env belum lengkap {missing}; login terkunci")
    return ThreadingHTTPServer(("0.0.0.0", port or int(os.environ.get("PORT", "8787"))), Handler)


if __name__ == "__main__":
    srv = serve()
    print(f"RusaAi Mode Flow control plane di :{srv.server_address[1]}")
    srv.serve_forever()
