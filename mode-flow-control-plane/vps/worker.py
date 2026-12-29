#!/usr/bin/env python3
"""Autostart CPU GGUF worker: no API key, tunnel, Google password or chat logging."""
import hmac
import json
import os
from pathlib import Path
import re
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from rusa_ai.local_model import LocalGGUFModel

WORKER_ORIGIN = "http://127.0.0.1:8790"
CONTROLLER = "http://127.0.0.1:8787"
MAX_BODY = 64 * 1024
MAX_MESSAGE = 12000  # existing runtime truncates above this: reject instead


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


class Runtime:
    def __init__(self, model, secret):
        self.model = model
        self.secret = secret
        self.ready = threading.Event()
        self.failed = threading.Event()
        self.busy = threading.Lock()
        self.epoch = time.time_ns() // 1_000_000

    def prepare(self):
        self.model.preflight()
        answer = self.model.generate("Jawab singkat: OK", max_tokens=16)
        if not isinstance(answer, str) or not answer.strip():
            raise RuntimeError("uji inferensi startup tidak menghasilkan teks")
        self.ready.set()

    def alive(self):
        proc = self.model._proc
        return self.ready.is_set() and not self.failed.is_set() and bool(proc and proc.is_alive())

    def heartbeat(self, stop):
        while not stop.is_set():
            if not self.alive():
                self.ready.clear()
                self.failed.set()
                return
            try:
                data = json.dumps({"endpoint": WORKER_ORIGIN, "epoch": self.epoch,
                                   "meta": {"runtime": "vps-gguf"}}).encode()
                req = urllib.request.Request(CONTROLLER + "/api/colab/heartbeat", data=data,
                    headers={"Content-Type": "application/json", "X-RusaAi-Worker": self.secret})
                with OPENER.open(req, timeout=5) as response:
                    if response.status != 200:
                        raise RuntimeError("heartbeat gagal")
            except (OSError, ValueError, RuntimeError):
                # Retry heartbeat only; never retry user inference.
                print("Heartbeat belum diterima; coba lagi pada interval berikutnya", flush=True)
            stop.wait(15)


class Handler(BaseHTTPRequestHandler):
    timeout = 10
    runtime = None

    def log_message(self, *args):
        pass

    def send_json(self, status, payload):
        raw = json.dumps(payload, ensure_ascii=True).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        runtime = self.runtime
        if self.path != "/chat":
            return self.send_json(404, {"error": "endpoint tidak ditemukan"})
        if not hmac.compare_digest(self.headers.get("X-RusaAi-Worker", "").encode(), runtime.secret.encode()):
            return self.send_json(401, {"error": "worker auth gagal"})
        try:
            size = int(self.headers.get("Content-Length", ""))
            if not 1 <= size <= MAX_BODY:
                raise ValueError("ukuran")
            data = json.loads(self.rfile.read(size))
            message = data["message"]
            if (not isinstance(data, dict) or set(data) != {"message"} or
                    not isinstance(message, str) or not message.strip() or
                    len(message) > MAX_MESSAGE):
                raise ValueError("pesan")
        except (ValueError, TypeError, KeyError, UnicodeError, OSError):
            return self.send_json(400, {"error": "pesan tidak sah atau terlalu panjang"})
        if not runtime.alive():
            return self.send_json(503, {"error": "model belum siap"})
        if not runtime.busy.acquire(blocking=False):
            return self.send_json(429, {"error": "worker sibuk"})
        try:
            if not runtime.alive():
                return self.send_json(503, {"error": "model belum siap"})
            answer = runtime.model.generate(message, max_tokens=256, temperature=0.2)
            if not isinstance(answer, str) or not answer.strip() or len(answer) > 32000:
                raise RuntimeError("hasil tidak valid")
            return self.send_json(200, {"reply": answer})
        except Exception:
            # No raw exception, user text, or fallback fabricated response.
            runtime.ready.clear()
            runtime.failed.set()
            return self.send_json(503, {"error": "inferensi gagal; worker perlu pemulihan"})
        finally:
            runtime.busy.release()


def load_runtime():
    secret = os.environ.get("RUSAAI_WORKER_SECRET", "")
    digest = os.environ.get("RUSA_MODEL_SHA256", "").lower()
    path = Path(os.environ["RUSA_MODEL_PATH"])
    if not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", secret):
        raise ValueError("worker secret wajib kuat")
    if not re.fullmatch(r"[0-9a-f]{64}", digest) or not path.is_absolute():
        raise ValueError("GGUF path absolut dan SHA256 publisher wajib")
    if os.environ.get("RUSA_FALLBACK_MODEL_PATH"):
        raise ValueError("fallback model tidak diizinkan tanpa pin terverifikasi")
    model = LocalGGUFModel(str(path), expected_sha256=digest, inference_timeout_sec=75)
    runtime = Runtime(model, secret)
    try:
        runtime.prepare()
    except Exception:
        model.close()
        raise
    return runtime


def main():
    os.umask(0o077)
    try:
        runtime = load_runtime()
    except Exception:
        print("Model belum siap: periksa GGUF, SHA256, llama.cpp, dan RAM. Tidak ada heartbeat.", flush=True)
        return 1
    Handler.runtime = runtime
    stop = threading.Event()
    with ThreadingHTTPServer(("127.0.0.1", 8790), Handler) as server:
        heart = threading.Thread(target=runtime.heartbeat, args=(stop,), daemon=True)
        heart.start()
        print("Smoke inferensi lulus; worker loopback :8790 siap", flush=True)
        try:
            server.timeout = 0.5
            while not runtime.failed.is_set():
                server.handle_request()
        finally:
            stop.set()
            heart.join(6)
            with runtime.busy:
                runtime.model.close()
    return 1  # systemd restart only the process, never the original message


if __name__ == "__main__":
    raise SystemExit(main())
