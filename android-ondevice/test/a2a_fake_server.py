#!/usr/bin/env python3
"""Agent A2A palsu lokal untuk uji integrasi A2aIT (loopback saja).
Pengganti bridge_fake_servers.py: server MCP palsunya dihapus di 3.23
bersama penghapusan total MCP dari APK."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading

class A2a(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        card = {"name": "Agent Riset", "description": "Mencari info", "version": "1.2.0",
                "capabilities": {"streaming": False},
                "supportedInterfaces": [{"url": f"http://127.0.0.1:{self.server.server_port}/a2a",
                                         "protocolBinding": "JSONRPC",
                                         "protocolVersion": "1.0"}],
                "skills": [{"id": "cari", "name": "Pencarian",
                            "description": "Mencari di web"}]}
        out = json.dumps(card).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out))); self.end_headers()
        self.wfile.write(out)
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        method = body.get("method", "")
        if method == "SendMessage":
            teks = body["params"]["message"]["parts"][0].get("text", "")
            task = {"id": "t-fake-1", "status": {"state": "TASK_STATE_COMPLETED"},
                    "artifacts": [{"artifactId": "a1", "name": "Hasil",
                                   "parts": [{"text": "jawaban agent untuk: " + teks}]}]}
            result = {"task": task}
        elif method == "GetTask":
            result = {"task": {"id": body["params"]["id"],
                               "status": {"state": "TASK_STATE_COMPLETED"},
                               "artifacts": [{"parts": [{"text": "selesai"}]}]}}
        else:
            result = {}
        out = json.dumps({"jsonrpc": "2.0", "id": body.get("id"), "result": result}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out))); self.end_headers()
        self.wfile.write(out)


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", 18766), A2a)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print("listening 18766", flush=True)
    threading.Event().wait()
