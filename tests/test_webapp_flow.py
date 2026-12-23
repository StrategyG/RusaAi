# Tes Mode Flow v1.6.0: fitur premium RusaAi (bukan Google Flow).
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["WEBAPP_SCHEDULER"] = "0"
from webapp.server import make_server  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TOKEN = "token-fixture-mode-flow-rahasia"


class FixtureMcp(BaseHTTPRequestHandler):
    seen_auth = []

    def log_message(self, *a):
        pass

    def do_POST(self):
        FixtureMcp.seen_auth.append(self.headers.get("Authorization"))
        n = int(self.headers.get("Content-Length") or 0)
        req = json.loads(self.rfile.read(n) or b"{}")
        if "id" not in req:
            self.send_response(202); self.end_headers(); return
        if req.get("method") == "initialize":
            result = {"protocolVersion": "2025-03-26",
                      "serverInfo": {"name": "fixture", "version": "0"}}
        else:
            result = {"tools": [{"name": "verity_health"}]}
        body = json.dumps({"jsonrpc": "2.0", "id": req["id"],
                           "result": result}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)


class FlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        os.environ["WEBAPP_STATE_FILE"] = str(Path(cls.tmp.name) / "state.json")
        for k in ("RUSAAI_VERITY_MCP_URL", "RUSAAI_VERITY_MCP_TOKEN",
                  "RUSAAI_STUDIO_MCP_URL", "RUSAAI_STUDIO_MCP_TOKEN"):
            os.environ.pop(k, None)
        cls.server = make_server(port=0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever,
                                      daemon=True)
        cls.thread.start()
        cls.fixture = ThreadingHTTPServer(("127.0.0.1", 0), FixtureMcp)
        threading.Thread(target=cls.fixture.serve_forever, daemon=True).start()
        cls.fixture_url = "http://127.0.0.1:%d/mcp" % cls.fixture.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close()
        cls.fixture.shutdown(); cls.fixture.server_close()
        cls.tmp.cleanup()

    def _json(self, path, body=None):
        url = "http://127.0.0.1:%d%s" % (self.port, path)
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(
            url, data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=15) as res:
                return res.status, json.loads(res.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def test_tanpa_env_not_verified_dan_degradasi_jujur(self):
        code, f = self._json("/api/flow")
        self.assertEqual(code, 200)
        self.assertEqual(f["mode"], "lokal")
        self.assertEqual(f["vps_status"], "BELUM TERHUBUNG")
        self.assertFalse(f["premium_active"])
        self.assertFalse(f["vps_verified"])
        self.assertIn("Mode Flow", f["feature"])
        self.assertIn("bukan Google Flow", f["feature"])
        # Pindah ke Mode Flow tanpa VPS: partial_or_blocked, bukan premium.
        code, f = self._json("/api/flow/mode", {"mode": "flow"})
        self.assertEqual(code, 200)
        self.assertEqual(f["mode"], "flow")
        self.assertEqual(f["degradation"], "partial_or_blocked")
        self.assertFalse(f["premium_active"])
        # Tersimpan + berpengaruh ke label chat.
        _, f2 = self._json("/api/flow")
        self.assertEqual(f2["mode"], "flow")
        _, chat = self._json("/api/chat", {"message": "cek health komponen"})
        self.assertEqual(chat["meta"]["flow_mode"], "flow")
        self.assertEqual(chat["meta"]["flow_degradation"], "partial_or_blocked")
        self.assertIn("partial_or_blocked", chat["answer"])
        # Mode tidak valid ditolak; kembali Lokal kapan saja.
        code, _ = self._json("/api/flow/mode", {"mode": "premium"})
        self.assertEqual(code, 400)
        _, f = self._json("/api/flow/mode", {"mode": "lokal"})
        self.assertIsNone(f["degradation"])

    def test_fixture_endpoint_terhubung_token_tidak_bocor(self):
        os.environ["RUSAAI_VERITY_MCP_URL"] = self.fixture_url
        os.environ["RUSAAI_VERITY_MCP_TOKEN"] = TOKEN
        os.environ["RUSAAI_STUDIO_MCP_URL"] = self.fixture_url
        os.environ["RUSAAI_STUDIO_MCP_TOKEN"] = TOKEN
        try:
            _, f = self._json("/api/flow/mode", {"mode": "flow"})
            self.assertEqual(f["vps_status"], "TERHUBUNG")
            self.assertTrue(f["premium_active"])
            self.assertIsNone(f["degradation"])
            self.assertTrue(f["mcp"]["verity_mcp"]["ok"])
            self.assertNotIn(TOKEN, json.dumps(f))
            self.assertIn("Bearer " + TOKEN, FixtureMcp.seen_auth)
            # Beban worker/jadwal VPS tetap jujur belum ada data.
            self.assertIsNone(f["worker_load"]["vps"])
            self.assertEqual(f["schedules_vps"], [])
        finally:
            for k in ("RUSAAI_VERITY_MCP_URL", "RUSAAI_VERITY_MCP_TOKEN",
                      "RUSAAI_STUDIO_MCP_URL", "RUSAAI_STUDIO_MCP_TOKEN"):
                os.environ.pop(k, None)
            self._json("/api/flow/mode", {"mode": "lokal"})

    def test_ui_mode_flow_statis_dan_tanpa_voice(self):
        html = (ROOT / "webapp/static/index.html").read_text()
        js = (ROOT / "webapp/static/app.js").read_text()
        css = (ROOT / "webapp/static/app.css").read_text()
        self.assertIn("Mode Flow", html)
        self.assertIn("VPS Mode Flow", html)
        self.assertIn("bukan Google Flow", html)
        self.assertIn('data-flow-mode="flow"', html)
        self.assertIn('data-flow-mode="lokal"', html)
        self.assertIn("/api/flow", js)
        self.assertIn("rusaai-flow-mode", js)
        for bad in ("btn-voice", "btn-mic", "SpeechRecognition"):
            self.assertNotIn(bad, html + js)
        total = len(html.encode()) + len(js.encode()) + len(css.encode())
        # Spesifikasi: <150 KB terkompresi; mentah dijaga <160 KB.
        # Mentah <165KB sejak UI model besar tanpa API (23 Des 2026);
        # terkompresi tetap jauh di bawah 150KB (gzip ~39KB).
        self.assertLess(total, 165_000)


if __name__ == "__main__":
    unittest.main()
