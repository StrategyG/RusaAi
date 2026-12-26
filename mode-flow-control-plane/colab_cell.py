#!/usr/bin/env python3
"""Cell RusaAi Mode Flow — dijalankan SEKALI di Colab sesudah user login Google.

Yang dilakukan cell ini di latar belakang (output cell boleh dilipat/disembunyikan):
  1. Menyalakan backend RusaAi lokal di Colab (port 8765, /health + /chat).
  2. Membuka tunnel publik ke backend itu (cloudflared quick tunnel bila ada;
     bila tidak, pakai RUSAAI_PUBLIC_ENDPOINT yang sudah Anda punya).
  3. Mendaftarkan alamat tunnel ke control plane + heartbeat tiap 15 detik,
     supaya device tahu Mode Flow online secara real-time.

Device tidak pernah melihat proses ini. Device hanya login kode Authenticator
ke control plane.

Env / Colab Secrets yang dibaca (jangan tulis nilainya di notebook):
  RUSAAI_CONTROL_PLANE   URL control plane, mis. https://rusaai.serv00.net
  RUSAAI_WORKER_SECRET   kunci bersama (sama dengan di control plane)
  RUSAAI_PUBLIC_ENDPOINT (opsional) alamat publik backend bila tunnel manual
"""
import json, os, re, subprocess, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8765
EPOCH = int(time.time())


class Backend(BaseHTTPRequestHandler):
    """Titik sambung backend RusaAi sebenarnya.

    Ganti isi /chat dengan pemanggilan worker/model RusaAi yang sudah ada
    (backend v11). Kerangka ini membuktikan jalur login->register->realtime.
    """
    def log_message(self, *a):
        pass

    def _json(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            self._json(200, {"status": "ok", "mode": "flow", "epoch": EPOCH})
        else:
            self._json(404, {"error": "tidak ditemukan"})

    def do_POST(self):
        if self.headers.get("X-RusaAi-Worker") != os.environ.get("RUSAAI_WORKER_SECRET"):
            return self._json(401, {"error": "worker secret salah"})
        if self.path != "/chat":
            return self._json(404, {"error": "tidak ditemukan"})
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        self._json(200, {"reply": f"[Mode Flow Colab] diterima: {body.get('message','')}",
                         "epoch": EPOCH})


def _post(url, payload):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json",
                 "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36",
                 "X-RusaAi-Worker": os.environ["RUSAAI_WORKER_SECRET"]})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"{}")


def open_tunnel() -> str:
    """Alamat publik backend: env manual, atau cloudflared quick tunnel."""
    manual = os.environ.get("RUSAAI_PUBLIC_ENDPOINT")
    if manual:
        return manual.rstrip("/")
    proc = subprocess.Popen(
        ["cloudflared", "tunnel", "--url", f"http://127.0.0.1:{PORT}"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in proc.stdout:                       # tunggu URL trycloudflare muncul
        m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", line)
        if m:
            threading.Thread(target=lambda: [None for _ in proc.stdout],
                             daemon=True).start()  # kuras output tunnel
            return m.group(0)
    raise RuntimeError("tunnel tidak terbit; isi RUSAAI_PUBLIC_ENDPOINT manual")


def main():
    os.environ.setdefault(
        "RUSAAI_CONTROL_PLANE",
        "https://rusaai-flow-dd7c4.containers.snapdeploy.app")
    if not os.environ.get("RUSAAI_WORKER_SECRET"):
        # Pairing: kode 6 digit dari halaman RusaAi sesudah login Authenticator
        # (tombol "Kode pairing Colab"). Secret tidak pernah diketik manual.
        import getpass
        code = getpass.getpass("Kode pairing 6 digit dari device: ").strip()
        req = urllib.request.Request(
            os.environ["RUSAAI_CONTROL_PLANE"].rstrip("/") + "/api/colab/pair",
            data=json.dumps({"code": code}).encode(),
            headers={"Content-Type": "application/json",
                     "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36"})
        with urllib.request.urlopen(req, timeout=60) as r:
            os.environ["RUSAAI_WORKER_SECRET"] = json.load(r)["worker_secret"]
        print("Pairing berhasil.")
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Backend)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    endpoint = open_tunnel()
    base = os.environ["RUSAAI_CONTROL_PLANE"].rstrip("/")
    _post(base + "/api/colab/register",
          {"endpoint": endpoint, "epoch": EPOCH, "meta": {"runtime": "colab"}})
    print("RusaAi Mode Flow ONLINE — device sekarang bisa login Authenticator.")
    while True:                                    # heartbeat = tanda hidup
        time.sleep(15)
        try:
            _post(base + "/api/colab/heartbeat", {"epoch": EPOCH})
        except Exception:
            try:                                   # control plane pindah/restart
                _post(base + "/api/colab/register",
                      {"endpoint": endpoint, "epoch": EPOCH})
            except Exception:
                pass


if __name__ == "__main__":
    main()
