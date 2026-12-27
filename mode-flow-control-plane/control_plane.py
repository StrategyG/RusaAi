#!/usr/bin/env python3
"""RusaAi Mode Flow — control plane (selalu hidup: Serv00/SnapDeploy/VPS).

Alur (tanpa Authenticator, keputusan user 27 Des 2026):
  Device pertama kali --POST /api/flow/pair--> token perangkat acak kuat
      (disimpan device, hash-nya disimpan control plane; satu device saja)
      + kode pairing sekali pakai untuk cell Colab
  Device --header Authorization: Bearer <token perangkat>--> status/wake/chat
  Colab cell (sekali Run sesudah login Google oleh user) --register+heartbeat-->
      control plane (alamat tunnel backend RusaAi di Colab)
  Device <--SSE real-time-- status Mode Flow (online/tidur) dari control plane
  Device --chat--> control plane --proxy--> backend Colab

Proses Colab tidak pernah ditampilkan ke device. Control plane tidak
menyimpan kata sandi Google dan tidak bisa menyalakan runtime Colab gratis
secara diam-diam (tidak ada API resmi); bila heartbeat berhenti, status
menjadi "tidur" dan device menawarkan tombol bangunkan (buka notebook).

Env wajib:
  RUSAAI_WORKER_SECRET        kunci bersama cell Colab <-> control plane
Hash token perangkat tersimpan di file secrets container; agar ikatan
bertahan redeploy free tier, pemilik juga bisa memasang hash-nya sebagai
env dashboard RUSAAI_DEVICE_TOKEN_SHA256 (hash saja, bukan token mentah).
Env opsional:
  RUSAAI_NOTEBOOK_URL         URL notebook Colab untuk tombol bangunkan
  RUSAAI_RESET_SECRET         rahasia dashboard untuk reset ikatan perangkat
                              (POST /api/flow/reset-binding, header
                              X-RusaAi-Reset; tanpa env ini reset mati 404)
  PORT                        default 8787
Hanya pustaka standar Python.
"""
import base64, hashlib, hmac, json, os, secrets, struct, threading, time
import urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HEARTBEAT_TTL = 45          # detik; heartbeat Colab tiap 15 detik
_lock = threading.Lock()
_state = {"endpoint": None, "epoch": None, "last_heartbeat": 0.0, "meta": {}}
_subscribers = []           # antrean SSE device


# ---------- token perangkat (pengikat satu device, tanpa login) ----------
_device = {"token_sha256": None}
_projects = {"items": [], "updated_at": None}   # sinkron proyek per perangkat terikat
_pair_attempts = []          # cap waktu percobaan /api/flow/pair (rate-limit)
PAIR_RATE_MAX = 10           # maks percobaan pairing per jam
PAIR_CODE_TTL = 300          # kode pairing berlaku 5 menit, sekali pakai


def _token_hash(token: str) -> str:
    return hashlib.sha256((token or "").encode()).hexdigest()


def _persist_device_hash() -> None:
    try:
        data = json.load(open(SECRETS_FILE))
    except Exception:
        data = {}
    if _device["token_sha256"]:
        data["RUSAAI_DEVICE_TOKEN_SHA256"] = _device["token_sha256"]
    else:
        data.pop("RUSAAI_DEVICE_TOKEN_SHA256", None)
    tmp = SECRETS_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.chmod(tmp, 0o600)
    os.replace(tmp, SECRETS_FILE)          # atomik: tak ada file setengah


def _persist_projects() -> None:
    try:
        data = json.load(open(SECRETS_FILE))
    except Exception:
        data = {}
    data["RUSAAI_PROJECTS"] = _projects
    if _device["token_sha256"]:
        data["RUSAAI_DEVICE_TOKEN_SHA256"] = _device["token_sha256"]
    tmp = SECRETS_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.chmod(tmp, 0o600)
    os.replace(tmp, SECRETS_FILE)


def verify_device_token(token: str) -> bool:
    bound = _device["token_sha256"]
    return bool(bound and token) and hmac.compare_digest(_token_hash(token), bound)


# ---------- setup satu-kali (provisioning env rahasia) ----------
# Token setup hanya ada di mesin pemilik; kode ini hanya menyimpan hash-nya.
# Endpoint menerima file env lewat HTTPS, menyimpan ke disk container
# (chmod 600), lalu mati permanen begitu setup selesai.
SETUP_TOKEN_SHA256 = "ee824a3683beaabd582da846dc60a6774b9a0b1862039f77d5820efe7444c71c"
SECRETS_FILE = os.environ.get("RUSAAI_SECRETS_FILE", "/app/.rusaai-secrets.json")
_SETUP_KEYS = ("RUSAAI_WORKER_SECRET", "RUSAAI_NOTEBOOK_URL")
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
    if data.get("RUSAAI_DEVICE_TOKEN_SHA256"):
        _device["token_sha256"] = data["RUSAAI_DEVICE_TOKEN_SHA256"]
    if isinstance(data.get("RUSAAI_PROJECTS"), dict):
        _projects.update(data["RUSAAI_PROJECTS"])
    # Env dashboard menang atas file: env bertahan redeploy, file container tidak.
    env_hash = os.environ.get("RUSAAI_DEVICE_TOKEN_SHA256", "").strip().lower()
    if len(env_hash) == 64 and all(c in "0123456789abcdef" for c in env_hash):
        _device["token_sha256"] = env_hash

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
        return verify_device_token(token)

    def _worker_ok(self) -> bool:
        if SETUP_REQUIRED:
            return False
        return hmac.compare_digest(
            self.headers.get("X-RusaAi-Worker", ""), os.environ["RUSAAI_WORKER_SECRET"])

    def do_POST(self):
        if self.path == "/api/login":                      # login dihapus (tanpa Authenticator)
            return self._json(410, {"error": "login tidak dipakai lagi; gunakan token perangkat dari pairing"})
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
            if "RUSAAI_WORKER_SECRET" not in found:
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
        elif self.path == "/api/flow/reset-binding":
            # Reset ikatan hanya oleh pemilik lewat rahasia dashboard.
            # Tanpa env RUSAAI_RESET_SECRET endpoint ini tidak ada (404),
            # jadi publik tidak bisa menebak/membuka ikatan perangkat.
            reset_secret = os.environ.get("RUSAAI_RESET_SECRET", "")
            if not reset_secret:
                return self._json(404, {"error": "tidak ditemukan"})
            if not hmac.compare_digest(self.headers.get("X-RusaAi-Reset", ""), reset_secret):
                return self._json(401, {"error": "rahasia reset salah",
                                        "error_code": "reset_secret_salah"})
            with _lock:
                _device["token_sha256"] = None
                _pairing.update(code=None, exp=0.0, attempts=0)
                _state.update(endpoint=None, epoch=None, last_heartbeat=0.0)
            _persist_device_hash()
            broadcast({"type": "flow", **flow_status()})
            self._json(200, {"ok": True, "bound": False,
                             "langkah": "pairing ulang dari HP pemilik; "
                                        "bila hash env dashboard terpasang, "
                                        "hapus/ubah env itu juga lalu redeploy"})
        elif self.path in ("/api/colab/register", "/api/colab/heartbeat"):
            if not self._worker_ok():
                return self._json(401, {"error": "worker secret salah"})
            body = self._body()
            ep = str(body.get("endpoint") or "")
            if ep and not (ep.startswith("https://")
                           or ep.startswith("http://127.0.0.1")
                           or ep.startswith("http://localhost")):
                return self._json(400, {"error": "endpoint worker harus https",
                                        "error_code": "endpoint_tidak_aman"})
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
        elif self.path == "/api/flow/pair":                # device: kode pairing + token perangkat
            now = time.time()
            with _lock:
                _pair_attempts[:] = [t for t in _pair_attempts if now - t < 3600]
                if len(_pair_attempts) >= PAIR_RATE_MAX:
                    return self._json(429, {"error": "terlalu banyak percobaan pairing, coba lagi nanti"})
                _pair_attempts.append(now)
            auth = self.headers.get("Authorization", "")
            token = auth[7:] if auth.startswith("Bearer ") else ""
            new_token = None
            if token:
                if not verify_device_token(token):
                    return self._json(401, {"error": "token perangkat tidak sah; ketuk Kode pairing di HP pemilik", "error_code": "device_token_tidak_sah"})
            elif _device["token_sha256"]:
                # Sudah ada device terikat: enrollment baru ditolak.
                return self._json(401, {"error": "perangkat sudah terikat; token perangkat wajib", "error_code": "sudah_terikat"})
            else:
                # Enrollment pertama: terbitkan token perangkat acak kuat.
                new_token = secrets.token_urlsafe(32)
                with _lock:
                    if _device["token_sha256"]:
                        return self._json(401, {"error": "perangkat sudah terikat; token perangkat wajib", "error_code": "sudah_terikat"})
                    _device["token_sha256"] = _token_hash(new_token)
                _persist_device_hash()
            code = str(secrets.randbelow(1000000)).zfill(6)
            with _lock:
                _pairing.update(code=code, exp=now + PAIR_CODE_TTL, attempts=0)
            resp = {"pairing_code": code, "berlaku_detik": PAIR_CODE_TTL,
                    "langkah": "masukkan kode ini di cell Colab RusaAi_Mode_Flow "
                               "sebelum kedaluwarsa, lalu Cek status di HP"}
            if new_token:
                resp["device_token"] = new_token
            self._json(200, resp)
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
        elif self.path == "/api/flow/projects":            # device: sinkron proyek (kirim)
            if not self._device_ok():
                return self._json(401, {"error": "token perangkat tidak sah; ketuk Kode pairing di HP pemilik", "error_code": "device_token_tidak_sah"})
            items = self._body().get("projects")
            if not isinstance(items, list) or len(items) > 200 or any(
                    not isinstance(p, dict) or not isinstance(p.get("nama"), str) for p in items):
                return self._json(400, {"error": "projects harus daftar maks 200 item {nama, catatan}"})
            with _lock:
                _projects["items"] = [{"nama": p["nama"][:200],
                                       "catatan": str(p.get("catatan", ""))[:20000]} for p in items]
                _projects["updated_at"] = time.time()
            _persist_projects()
            self._json(200, {"ok": True, "count": len(_projects["items"]),
                             "updated_at": _projects["updated_at"]})
        elif self.path == "/api/flow/wake":                # device: bangunkan Mode Flow
            if not self._device_ok():
                return self._json(401, {"error": "token perangkat tidak sah; ketuk Kode pairing di HP pemilik", "error_code": "device_token_tidak_sah"})
            st = flow_status()
            if st["state"] == "online":
                self._json(200, {"action": "ready", **st})
            else:
                # Colab gratis tidak bisa dinyalakan diam-diam dari server.
                self._json(200, {"action": "open_notebook", **st})
        elif self.path == "/api/flow/chat":                # device -> proxy -> Colab
            if not self._device_ok():
                return self._json(401, {"error": "token perangkat tidak sah; ketuk Kode pairing di HP pemilik", "error_code": "device_token_tidak_sah"})
            if flow_status()["state"] != "online":
                return self._json(503, {"error": "Mode Flow tidur: Colab belum hidup, Run cell notebook lalu Cek status", "error_code": "flow_tidur", **flow_status()})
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
                             "flow": flow_status()["state"],
                             "bound": bool(_device["token_sha256"]),
                             "reset_tersedia": bool(os.environ.get("RUSAAI_RESET_SECRET")),
                             "versi": "1.9"})
        elif self.path == "/api/flow/status":
            if not self._device_ok():
                return self._json(401, {"error": "token perangkat tidak sah; ketuk Kode pairing di HP pemilik", "error_code": "device_token_tidak_sah"})
            self._json(200, flow_status())
        elif self.path == "/api/flow/projects":            # device: sinkron proyek (tarik)
            if not self._device_ok():
                return self._json(401, {"error": "token perangkat tidak sah; ketuk Kode pairing di HP pemilik", "error_code": "device_token_tidak_sah"})
            with _lock:
                self._json(200, {"projects": list(_projects["items"]),
                                 "updated_at": _projects["updated_at"]})
        elif self.path.startswith("/api/flow/events"):              # SSE real-time ke device
            if not self._device_ok():
                return self._json(401, {"error": "token perangkat tidak sah; ketuk Kode pairing di HP pemilik", "error_code": "device_token_tidak_sah"})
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
    missing = [n for n in ("RUSAAI_WORKER_SECRET",) if not os.environ.get(n)]
    SETUP_REQUIRED = bool(missing)
    if missing:
        print(f"MODE SETUP: env belum lengkap {missing}; worker terkunci")
    return ThreadingHTTPServer(("0.0.0.0", port or int(os.environ.get("PORT", "8787"))), Handler)


if __name__ == "__main__":
    srv = serve()
    print(f"RusaAi Mode Flow control plane di :{srv.server_address[1]}")
    srv.serve_forever()
