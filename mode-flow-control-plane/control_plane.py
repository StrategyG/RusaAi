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

SSE (C7): jalur utama header Authorization (klien non-browser) atau tiket
sekali pakai berumur pendek dari POST /api/flow/events-ticket (EventSource
browser, dipakai device.html). Query `?token=` token perangkat penuh hanya
fallback kompatibilitas klien lama/APK: pemakaiannya dihitung dan dilaporkan
di /health (jumlah saja, tanpa nilai), dan hanya diterima di path events.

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
import hashlib, hmac, json, os, secrets, threading, time
import urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HEARTBEAT_TTL = 45          # detik; heartbeat Colab tiap 15 detik
VERSI = "1.10.1"
MAX_BODY = 64 * 1024        # batas body JSON umum
MAX_BODY_PROJECTS = 1024 * 1024
MAX_BODY_SETUP = 16 * 1024
MAX_RESP_WORKER = 256 * 1024
MAX_MESSAGE = 16000
MAX_SUBSCRIBERS = 8
TICKET_TTL = 60             # tiket SSE sekali pakai, detik
_lock = threading.Lock()
_persist_lock = threading.Lock()
_state = {"endpoint": None, "epoch": None, "last_heartbeat": 0.0, "meta": {}}
_subscribers = []           # antrean SSE device
_tickets = {}               # sha256(tiket) -> kedaluwarsa (sekali pakai)
_sse_query_fallback = [0]   # hitungan pemakaian ?token= lama (C7)


# ---------- token perangkat (pengikat satu device, tanpa login) ----------
_device = {"token_sha256": None}
_projects = {"items": [], "updated_at": None}   # sinkron proyek per perangkat terikat
_pair_attempts = []          # cap waktu percobaan /api/flow/pair (rate-limit)
PAIR_RATE_MAX = 10           # maks percobaan pairing per jam
PAIR_CODE_TTL = 300          # kode pairing berlaku 5 menit, sekali pakai


def _token_hash(token: str) -> str:
    return hashlib.sha256((token or "").encode()).hexdigest()


def _tulis_secrets_atomik(data: dict) -> None:
    tmp = SECRETS_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.chmod(tmp, 0o600)
    os.replace(tmp, SECRETS_FILE)          # atomik: tak ada file setengah


def _persist() -> bool:
    """Simpan hash token + proyek. False bila gagal (pemanggil wajib jujur
    ke klien, bukan crash yang menghilangkan token yang baru diterbitkan)."""
    with _persist_lock:
        try:
            try:
                data = json.load(open(SECRETS_FILE))
                if not isinstance(data, dict):
                    data = {}
            except Exception:
                data = {}
            if _device["token_sha256"]:
                data["RUSAAI_DEVICE_TOKEN_SHA256"] = _device["token_sha256"]
            else:
                data.pop("RUSAAI_DEVICE_TOKEN_SHA256", None)
            data["RUSAAI_PROJECTS"] = _projects
            _tulis_secrets_atomik(data)
            return True
        except Exception:
            return False


def _persist_device_hash() -> bool:
    return _persist()


def _persist_projects() -> bool:
    return _persist()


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
    if not isinstance(data, dict):
        return
    for k in _SETUP_KEYS:
        v = data.get(k)
        if isinstance(v, str) and v and not os.environ.get(k):
            os.environ[k] = v
    h = data.get("RUSAAI_DEVICE_TOKEN_SHA256")
    if isinstance(h, str) and len(h) == 64:
        _device["token_sha256"] = h.lower()
    if isinstance(data.get("RUSAAI_PROJECTS"), dict):
        items = data["RUSAAI_PROJECTS"].get("items")
        if isinstance(items, list):
            _projects["items"] = [p for p in items if isinstance(p, dict)
                                  and isinstance(p.get("nama"), str)][:200]
        _projects["updated_at"] = data["RUSAAI_PROJECTS"].get("updated_at")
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
        if len(q) < 32:                     # antrean dibatasi, tak tumbuh liar
            q.append(event)


def _endpoint_aman(ep) -> bool:
    """https publik, atau http loopback persis (bukan 127.0.0.1.evil.com)."""
    if not isinstance(ep, str) or not ep or len(ep) > 512:
        return False
    try:
        u = urlparse(ep)
    except Exception:
        return False
    try:
        port = u.port
    except ValueError:
        return False
    if (u.username is not None or u.password is not None or not u.hostname
            or u.query or u.fragment or u.path not in ("", "/")
            or port == 0 or any(ch.isspace() for ch in ep)):
        return False
    if u.scheme == "https":
        return True
    return u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost", "::1")


class NoWorkerRedirect(urllib.request.HTTPRedirectHandler):
    """Never forward the worker secret or request body to a redirected URL."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_WORKER_OPENER = urllib.request.build_opener(NoWorkerRedirect())


class Handler(BaseHTTPRequestHandler):
    timeout = 30                            # anti koneksi menggantung (slowloris)

    def log_message(self, *a):  # jangan bocorkan kode/token ke log
        pass

    def _headers_aman(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")

    def _json(self, code: int, obj: dict) -> None:
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self._headers_aman()
        self.end_headers()
        self.wfile.write(data)

    def _body(self, maks: int = MAX_BODY) -> dict | None:
        """Body JSON object berbatas ukuran. None = tidak valid/terlalu besar
        (fail-closed; pemanggil membalas 400/413, bukan crash)."""
        try:
            panjang = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            return None
        if panjang < 0 or panjang > maks:
            return None
        try:
            mentah = self.rfile.read(panjang) if panjang else b"{}"
            data = json.loads(mentah or b"{}")
        except Exception:
            return None
        return data if isinstance(data, dict) else None

    def _body_wajib(self, maks: int = MAX_BODY) -> dict | None:
        body = self._body(maks)
        if body is None:
            self._json(400, {"error": "body JSON tidak valid atau melebihi batas ukuran",
                             "error_code": "body_tidak_valid"})
        return body

    def _device_ok(self) -> bool:
        auth = self.headers.get("Authorization", "")
        token = auth[7:] if auth.startswith("Bearer ") else ""
        return verify_device_token(token)

    def _sse_ok(self) -> bool:
        """SSE: header Authorization (utama) > tiket sekali pakai >
        ?token= lama (fallback kompatibilitas, dihitung untuk audit C7)."""
        if self._device_ok():
            return True
        qs = parse_qs(urlparse(self.path).query)
        tiket = (qs.get("ticket") or [""])[0]
        if tiket:
            with _lock:
                exp = _tickets.pop(_token_hash(tiket), None)  # sekali pakai
            return bool(exp and time.time() < exp)
        token = (qs.get("token") or [""])[0]
        if token and verify_device_token(token):
            _sse_query_fallback[0] += 1
            return True
        return False

    def _worker_ok(self) -> bool:
        if SETUP_REQUIRED:
            return False
        secret = os.environ.get("RUSAAI_WORKER_SECRET", "")
        return bool(secret) and hmac.compare_digest(
            self.headers.get("X-RusaAi-Worker", ""), secret)

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/login":                      # login dihapus (tanpa Authenticator)
            return self._json(410, {"error": "login tidak dipakai lagi; gunakan token perangkat dari pairing"})
        elif path == "/setup/env":
            if not SETUP_REQUIRED:
                return self._json(410, {"error": "setup sudah selesai, endpoint mati"})
            _setup_attempts[0] += 1
            if _setup_attempts[0] > 5:
                return self._json(429, {"error": "terlalu banyak percobaan setup"})
            token = self.headers.get("X-Setup-Token", "")
            if not hmac.compare_digest(
                    hashlib.sha256(token.encode()).hexdigest(), SETUP_TOKEN_SHA256):
                return self._json(401, {"error": "token setup salah"})
            try:
                panjang = int(self.headers.get("Content-Length", 0))
            except (TypeError, ValueError):
                panjang = -1
            if panjang < 0 or panjang > MAX_BODY_SETUP:
                return self._json(413, {"error": "body setup melebihi batas ukuran"})
            try:
                raw = self.rfile.read(panjang).decode()
            except Exception:
                return self._json(400, {"error": "body setup tidak terbaca"})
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
            try:
                with _persist_lock:
                    _tulis_secrets_atomik(found)
            except Exception:
                return self._json(500, {"error": "gagal menyimpan secrets ke disk container",
                                        "error_code": "persistensi_gagal"})
            for k, v in found.items():
                os.environ[k] = v
            globals()["SETUP_REQUIRED"] = False
            self._json(200, {"ok": True, "setup_required": False,
                             "terpasang": sorted(found)})
        elif path == "/api/flow/reset-binding":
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
                _tickets.clear()
            tersimpan = _persist_device_hash()
            broadcast({"type": "flow", **flow_status()})
            self._json(200, {"ok": True, "bound": False,
                             "persistensi": "tersimpan" if tersimpan else "gagal",
                             "langkah": "pairing ulang dari HP pemilik; "
                                        "bila hash env dashboard terpasang, "
                                        "hapus/ubah env itu juga lalu redeploy"})
        elif path in ("/api/colab/register", "/api/colab/heartbeat"):
            if not self._worker_ok():
                return self._json(401, {"error": "worker secret salah"})
            body = self._body_wajib()
            if body is None:
                return
            ep = body.get("endpoint")
            if ep is not None and ep != "" and not _endpoint_aman(ep):
                return self._json(400, {"error": "endpoint worker harus https atau http loopback persis",
                                        "error_code": "endpoint_tidak_aman"})
            epoch = body.get("epoch")
            if epoch is not None and not isinstance(epoch, (int, float)):
                return self._json(400, {"error": "epoch harus angka",
                                        "error_code": "epoch_tidak_valid"})
            meta = body.get("meta")
            if meta is not None and (not isinstance(meta, dict)
                                     or len(json.dumps(meta)) > 2048):
                return self._json(400, {"error": "meta harus object kecil",
                                        "error_code": "meta_tidak_valid"})
            was_online = flow_status()["state"] == "online"
            with _lock:
                if ep:
                    _state["endpoint"] = ep.rstrip("/")
                if epoch is not None:
                    _state["epoch"] = epoch
                if meta is not None:
                    _state["meta"] = meta
                _state["last_heartbeat"] = time.time()
            if not was_online:
                broadcast({"type": "flow", **flow_status()})
            self._json(200, {"ok": True})
        elif path == "/api/flow/pair":                # device: kode pairing + token perangkat
            now = time.time()
            with _lock:
                _pair_attempts[:] = [t for t in _pair_attempts if now - t < 3600]
                if len(_pair_attempts) >= PAIR_RATE_MAX:
                    return self._json(429, {"error": "terlalu banyak percobaan pairing, coba lagi nanti"})
                _pair_attempts.append(now)
            auth = self.headers.get("Authorization", "")
            token = auth[7:] if auth.startswith("Bearer ") else ""
            new_token = None
            persistensi = "tersimpan"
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
                if not _persist_device_hash():
                    # Token tetap diterbitkan (ikatan hidup di memori) tetapi
                    # klien/pemilik diberi tahu jujur: pasang hash sebagai env
                    # dashboard agar bertahan redeploy.
                    persistensi = "gagal"
            code = str(secrets.randbelow(1000000)).zfill(6)
            with _lock:
                _pairing.update(code=code, exp=now + PAIR_CODE_TTL, attempts=0)
            resp = {"pairing_code": code, "berlaku_detik": PAIR_CODE_TTL,
                    "persistensi": persistensi,
                    "langkah": "masukkan kode ini di cell Colab RusaAi_Mode_Flow "
                               "sebelum kedaluwarsa, lalu Cek status di HP"}
            if new_token:
                resp["device_token"] = new_token
            self._json(200, resp)
        elif path == "/api/flow/events-ticket":       # tiket SSE sekali pakai (C7)
            if not self._device_ok():
                return self._json(401, {"error": "token perangkat tidak sah; ketuk Kode pairing di HP pemilik", "error_code": "device_token_tidak_sah"})
            tiket = secrets.token_urlsafe(32)
            now = time.time()
            with _lock:
                for h in [h for h, exp in _tickets.items() if exp < now]:
                    del _tickets[h]
                _tickets[_token_hash(tiket)] = now + TICKET_TTL
            self._json(200, {"ticket": tiket, "berlaku_detik": TICKET_TTL,
                             "langkah": "buka /api/flow/events?ticket=<tiket> "
                                        "sekali pakai sebelum kedaluwarsa"})
        elif path == "/api/colab/pair":               # cell Colab: tukar kode
            if SETUP_REQUIRED:
                return self._json(503, {"error": "control plane belum setup",
                                        "error_code": "setup_required"})
            body = self._body_wajib()
            if body is None:
                return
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
        elif path == "/api/flow/projects":            # device: sinkron proyek (kirim)
            if not self._device_ok():
                return self._json(401, {"error": "token perangkat tidak sah; ketuk Kode pairing di HP pemilik", "error_code": "device_token_tidak_sah"})
            body = self._body_wajib(MAX_BODY_PROJECTS)
            if body is None:
                return
            items = body.get("projects")
            if not isinstance(items, list) or len(items) > 200 or any(
                    not isinstance(p, dict) or not isinstance(p.get("nama"), str) for p in items):
                return self._json(400, {"error": "projects harus daftar maks 200 item {nama, catatan}"})
            with _lock:
                _projects["items"] = [{"nama": p["nama"][:200],
                                       "catatan": str(p.get("catatan", ""))[:20000]} for p in items]
                _projects["updated_at"] = time.time()
            tersimpan = _persist_projects()
            self._json(200, {"ok": True, "count": len(_projects["items"]),
                             "persistensi": "tersimpan" if tersimpan else "gagal",
                             "updated_at": _projects["updated_at"]})
        elif path == "/api/flow/wake":                # device: bangunkan Mode Flow
            if not self._device_ok():
                return self._json(401, {"error": "token perangkat tidak sah; ketuk Kode pairing di HP pemilik", "error_code": "device_token_tidak_sah"})
            st = flow_status()
            if st["state"] == "online":
                self._json(200, {"action": "ready", **st})
            else:
                # Colab gratis tidak bisa dinyalakan diam-diam dari server.
                self._json(200, {"action": "open_notebook", **st})
        elif path == "/api/flow/chat":                # device -> proxy -> Colab
            if not self._device_ok():
                return self._json(401, {"error": "token perangkat tidak sah; ketuk Kode pairing di HP pemilik", "error_code": "device_token_tidak_sah"})
            body = self._body_wajib()
            if body is None:
                return
            pesan = body.get("message")
            if not isinstance(pesan, str) or not pesan.strip() \
                    or len(pesan) > MAX_MESSAGE:
                return self._json(400, {"error": "message wajib teks 1-16000 karakter",
                                        "error_code": "message_tidak_valid"})
            with _lock:
                st = flow_status()
                target = _state["endpoint"]
                epoch = _state["epoch"]
            if st["state"] != "online" or not _endpoint_aman(target):
                return self._json(503, {"error": "Mode Flow tidur: Colab belum hidup, Run cell notebook lalu Cek status", "error_code": "flow_tidur", **st})
            req = urllib.request.Request(
                target + "/chat",
                data=json.dumps({"message": pesan}).encode(),
                headers={"Content-Type": "application/json",
                         "X-RusaAi-Worker": os.environ["RUSAAI_WORKER_SECRET"]})
            try:
                with _WORKER_OPENER.open(req, timeout=120) as r:
                    mentah = r.read(MAX_RESP_WORKER + 1)
                if len(mentah) > MAX_RESP_WORKER:
                    return self._json(502, {"error": "respons backend Colab melebihi batas ukuran",
                                            "error_code": "respons_worker_terlalu_besar"})
                data = json.loads(mentah or b"{}")
                if not isinstance(data, dict) \
                        or not isinstance(data.get("reply"), str) \
                        or not data["reply"].strip():
                    return self._json(502, {"error": "respons backend Colab tidak sesuai kontrak {reply}",
                                            "error_code": "respons_worker_tidak_valid"})
                reply = {"reply": data["reply"]}
                if isinstance(epoch, (int, float)):
                    reply["epoch"] = epoch
                self._json(200, reply)
            except urllib.error.HTTPError as e:
                # Error worker diteruskan jujur (status + error_code), bukan
                # dibungkus jadi jawaban palsu dan tanpa bocor URL/exception.
                if 300 <= e.code < 400:
                    return self._json(502, {"error": "redirect backend Colab ditolak",
                                            "error_code": "worker_redirect_ditolak"})
                # Do not expose arbitrary worker diagnostic text or secrets.
                status = e.code if 400 <= e.code <= 599 else 502
                self._json(status, {"error": "backend Colab menolak permintaan",
                                    "error_code": "worker_error"})
            except Exception:
                self._json(502, {"error": "backend Colab tidak menjawab",
                                 "error_code": "worker_tidak_menjawab"})
        else:
            self._json(404, {"error": "tidak ditemukan"})

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/health":
            # C6: status setup jujur sesudah redeploy (secrets container
            # hilang) tanpa membocorkan nilai rahasia apa pun — boolean saja.
            self._json(200, {"ok": True, "setup_required": SETUP_REQUIRED,
                             "flow": flow_status()["state"],
                             "bound": bool(_device["token_sha256"]),
                             "reset_tersedia": bool(os.environ.get("RUSAAI_RESET_SECRET")),
                             "worker_secret_terpasang": bool(os.environ.get("RUSAAI_WORKER_SECRET")),
                             "device_hash_env_terpasang": bool(os.environ.get("RUSAAI_DEVICE_TOKEN_SHA256")),
                             "notebook_url_terpasang": bool(os.environ.get("RUSAAI_NOTEBOOK_URL")),
                             "sse_query_token_fallback_terpakai": _sse_query_fallback[0],
                             "versi": VERSI})
        elif path == "/api/flow/status":
            if not self._device_ok():
                return self._json(401, {"error": "token perangkat tidak sah; ketuk Kode pairing di HP pemilik", "error_code": "device_token_tidak_sah"})
            self._json(200, flow_status())
        elif path == "/api/flow/projects":            # device: sinkron proyek (tarik)
            if not self._device_ok():
                return self._json(401, {"error": "token perangkat tidak sah; ketuk Kode pairing di HP pemilik", "error_code": "device_token_tidak_sah"})
            with _lock:
                self._json(200, {"projects": list(_projects["items"]),
                                 "updated_at": _projects["updated_at"]})
        elif path == "/api/flow/events":              # SSE real-time ke device
            if not self._sse_ok():
                return self._json(401, {"error": "token perangkat tidak sah; ketuk Kode pairing di HP pemilik", "error_code": "device_token_tidak_sah"})
            queue: list = []
            with _lock:
                if len(_subscribers) >= MAX_SUBSCRIBERS:
                    return self._json(429, {"error": "terlalu banyak koneksi SSE",
                                            "error_code": "sse_penuh"})
                _subscribers.append(queue)
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self._headers_aman()
                self.end_headers()
                last = None
                detak = 0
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
                    detak += 1
                    if detak >= 15:                        # komentar heartbeat anti-proxy-timeout
                        detak = 0
                        self.wfile.write(b": detak\n\n")
                        self.wfile.flush()
                    time.sleep(1)
            except (BrokenPipeError, ConnectionResetError, TimeoutError, OSError):
                pass
            finally:
                with _lock:
                    if queue in _subscribers:
                        _subscribers.remove(queue)
        elif path in ("/", "/index.html"):
            page = os.path.join(os.path.dirname(os.path.abspath(__file__)), "device.html")
            try:
                data = open(page, "rb").read()
            except OSError:
                return self._json(404, {"error": "device.html tidak ada"})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self._headers_aman()
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; script-src 'unsafe-inline'; "
                             "style-src 'unsafe-inline'; frame-ancestors 'none'")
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
    return ThreadingHTTPServer(
        ("0.0.0.0", port if port is not None
         else int(os.environ.get("PORT", "8787"))), Handler)


if __name__ == "__main__":
    srv = serve()
    print(f"RusaAi Mode Flow control plane di :{srv.server_address[1]}")
    srv.serve_forever()
