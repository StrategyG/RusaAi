#!/usr/bin/env python3
"""Private, single-VM Mode Flow adapter for the existing APK 3.47 contract."""
import hmac
import os
from pathlib import Path
import re
import sys
import urllib.request
from http.server import ThreadingHTTPServer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import control_plane as cp

WORKER = "http://127.0.0.1:8790"


def strong_secret(name):
    value = os.environ.get(name, "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", value):
        raise ValueError(f"{name}: gunakan token acak URL-safe minimal 32 byte")
    return value


def configure():
    worker = strong_secret("RUSAAI_WORKER_SECRET")
    enroll = strong_secret("RUSAAI_ENROLL_SECRET")
    if hmac.compare_digest(worker, enroll):
        raise ValueError("Rahasia worker dan enrollment harus berbeda")
    state = Path(os.environ["RUSAAI_SECRETS_FILE"])
    if not state.is_absolute() or not state.parent.is_dir():
        raise ValueError("Lokasi state persisten wajib berupa path absolut")
    if state.exists():
        if state.is_symlink() or state.stat().st_mode & 0o077:
            raise ValueError("State bukan file privat 0600")
        import json
        data = json.loads(state.read_text())
        if not isinstance(data, dict) or not re.fullmatch(
                r"[0-9a-f]{64}", data.get("RUSAAI_DEVICE_TOKEN_SHA256", "")):
            raise ValueError("State rusak atau hash ikatan hilang; pulihkan backup secara manual")
    for key in ("RUSAAI_DEVICE_TOKEN_SHA256", "RUSAAI_NOTEBOOK_URL", "RUSAAI_RESET_SECRET"):
        if os.environ.get(key):
            raise ValueError(f"{key} tidak digunakan dalam mode VPS")
    cp.SECRETS_FILE = str(state)
    cp._load_secrets_file()
    cp.SETUP_REQUIRED = False
    cp.VERSI = "1.11-vps-candidate"
    # Controller and worker run on the same host. Never send worker credentials
    # or chat to an externally registered origin (including redirect).
    cp._endpoint_aman = lambda endpoint: endpoint == WORKER
    cp._WORKER_OPENER = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), cp.NoWorkerRedirect())
    return enroll


class VPSHandler(cp.Handler):
    enroll_secret = None

    def _json(self, code, obj):
        if (code == 200 and self.path.split('?', 1)[0] == '/api/flow/pair'
                and obj.get('device_token') and obj.get('persistensi') != 'tersimpan'):
            # Unlike a transient demo plane, new VPS enrollment requires durable
            # binding. No token delivered when writing the private state failed.
            with cp._lock:
                cp._device["token_sha256"] = None
                cp._pairing.update(code=None, exp=0.0, attempts=0)
            return super()._json(503, {"error": "ikatan tidak tersimpan, cek disk VPS",
                                       "error_code": "persistensi_gagal"})
        if code == 200 and self.path.split('?', 1)[0] in (
            '/health', '/api/flow/status', '/api/flow/pair', '/api/flow/wake'
        ):
            obj = {**obj, 'runtime': 'vps'}
            if self.path.split('?', 1)[0] == '/api/flow/pair':
                obj['langkah'] = 'Periksa status worker VPS; kode Colab tidak diperlukan.'
        return super()._json(code, obj)

    def _sse_ok(self):
        # Only bearer or one-use event ticket, never full token in URL.
        from urllib.parse import parse_qs, urlparse
        if "token" in parse_qs(urlparse(self.path).query, keep_blank_values=True):
            return False
        return super()._sse_ok()

    def do_POST(self):
        from urllib.parse import urlparse
        path = urlparse(self.path).path
        if path in ("/setup/env", "/api/colab/pair", "/api/flow/reset-binding"):
            return self._json(404, {"error": "endpoint dinonaktifkan pada VPS"})
        if path == "/api/flow/pair" and not self._device_ok():
            if cp._device["token_sha256"] or not self.enroll_secret or not hmac.compare_digest(
                self.headers.get("X-RusaAi-Enrollment", "").encode(), self.enroll_secret.encode()
            ):
                return self._json(403, {"error": "enrollment hanya dari jaringan privat pemilik"})
        if path == "/api/flow/wake":
            if not self._device_ok():
                return self._json(401, {"error": "token perangkat tidak sah"})
            st = cp.flow_status()
            # systemd runs the worker; there is no hidden VM-start/Colab API.
            return self._json(200, {"action": "ready" if st["state"] == "online"
                                   else "check_status", **st})
        return super().do_POST()

    def do_GET(self):
        if self.path.split("?", 1)[0] in ("/", "/index.html"):
            return self._json(404, {"error": "gunakan aplikasi RusaAi"})
        return super().do_GET()


def serve(port=8787):
    VPSHandler.enroll_secret = configure()
    return ThreadingHTTPServer(("127.0.0.1", port), VPSHandler)


if __name__ == "__main__":
    os.umask(0o077)
    with serve() as server:
        print("Flow VPS controller: loopback :8787", flush=True)
        server.serve_forever()
