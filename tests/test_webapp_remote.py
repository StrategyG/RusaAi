# Tes mode remote MCP (VPS) aplikasi web lokal.
# Server MCP di sini adalah FIXTURE TES di loopback — bukan bukti VPS hidup.
import json
import os
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from webapp.remote_mcp import (  # noqa: E402
    ENV_STUDIO_TOKEN, ENV_STUDIO_URL, ENV_TIMEOUT, ENV_VERITY_TOKEN,
    ENV_VERITY_URL, call_remote_studio_policy, probe_remote, validate_url,
)
from webapp.server import app_health  # noqa: E402

TOKEN = "token-fixture-rahasia-123"


class FixtureMcpHandler(BaseHTTPRequestHandler):
    mode = "json"          # json | sse | slow | redirect
    seen_auth = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        type(self).seen_auth.append(self.headers.get("Authorization"))
        if type(self).mode == "redirect":
            self.send_response(302)
            self.send_header("Location", "https://contoh.invalid/mcp")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if type(self).mode == "slow":
            time.sleep(3)
        method = body.get("method")
        if method == "notifications/initialized":
            self.send_response(202)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if self.headers.get("Authorization") != "Bearer " + TOKEN:
            payload = {"jsonrpc": "2.0", "id": body.get("id"),
                       "error": {"code": -32001, "message": "unauthorized"}}
            return self._send(401, payload)
        if method == "initialize":
            result = {"protocolVersion": "2025-03-26", "capabilities": {},
                      "serverInfo": {"name": "fixture-mcp", "version": "0.0.1"}}
        elif method == "tools/list":
            result = {"tools": [{"name": "studio_health"},
                                {"name": "policy_evaluate"}]}
        elif method == "tools/call":
            result = {"structuredContent": {
                "policy": {"decision": "ALLOW", "tool": "verity_health",
                           "reason": "fixture", "rule_id": "fixture"},
                "cost": 0}}
        else:
            result = {}
        payload = {"jsonrpc": "2.0", "id": body.get("id"), "result": result}
        if type(self).mode == "sse":
            data = ("event: message\ndata: %s\n\n" % json.dumps(payload)).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Mcp-Session-Id", "fixture-session")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self._send(200, payload, session=True)

    def _send(self, code, payload, session=False):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        if session:
            self.send_header("Mcp-Session-Id", "fixture-session")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class RemoteMcpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureMcpHandler)
        cls.server.daemon_threads = True
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever,
                                      daemon=True)
        cls.thread.start()
        cls.url = "http://127.0.0.1:%d/mcp?kunci=query-rahasia" % cls.port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        FixtureMcpHandler.mode = "json"
        FixtureMcpHandler.seen_auth = []

    def _env(self, **kw):
        base = {ENV_VERITY_URL: "", ENV_VERITY_TOKEN: "",
                ENV_STUDIO_URL: "", ENV_STUDIO_TOKEN: "", ENV_TIMEOUT: "2"}
        base.update(kw)
        return mock.patch.dict(os.environ, base)

    def test_belum_terkonfigurasi_not_verified(self):
        with self._env():
            r = probe_remote("Verity MCP", ENV_VERITY_URL, ENV_VERITY_TOKEN)
        self.assertEqual(r["status"], "NOT VERIFIED")
        self.assertFalse(r["ok"])
        self.assertFalse(r["configured"])
        self.assertEqual(r["location"], "remote (VPS)")

    def test_health_tanpa_env_remote_not_verified_dan_label_lokal_uji(self):
        with self._env():
            h = app_health()
        dep = h["deployment"]
        self.assertEqual(dep["rusaai"]["location"], "lokal")
        self.assertEqual(dep["verity_mcp"]["status"], "NOT VERIFIED")
        self.assertEqual(dep["zero_cost_studio_mcp"]["status"], "NOT VERIFIED")
        self.assertFalse(h["remote_ok"])
        self.assertEqual(h["zero_cost_studio"]["source"], "lokal (uji)")
        self.assertEqual(h["verity"]["source"], "lokal (uji)")

    def test_probe_sukses_fixture_loopback_auth_dan_tanpa_bocor(self):
        with self._env(**{ENV_STUDIO_URL: self.url,
                          ENV_STUDIO_TOKEN: TOKEN}):
            r = probe_remote("Zero-Cost Studio MCP",
                             ENV_STUDIO_URL, ENV_STUDIO_TOKEN)
        self.assertEqual(r["status"], "TERHUBUNG")
        self.assertTrue(r["ok"])
        self.assertEqual(r["tools"], ["studio_health", "policy_evaluate"])
        self.assertIn("Bearer " + TOKEN, FixtureMcpHandler.seen_auth)
        text = json.dumps(r)
        self.assertNotIn(TOKEN, text)
        self.assertNotIn("query-rahasia", text)
        self.assertNotIn("?", r["endpoint"])

    def test_probe_sukses_respons_sse(self):
        FixtureMcpHandler.mode = "sse"
        with self._env(**{ENV_VERITY_URL: self.url,
                          ENV_VERITY_TOKEN: TOKEN}):
            r = probe_remote("Verity MCP", ENV_VERITY_URL, ENV_VERITY_TOKEN)
        self.assertEqual(r["status"], "TERHUBUNG")
        self.assertEqual(r["tool_count"], 2)

    def test_auth_salah_gagal_jujur_tanpa_bocor(self):
        with self._env(**{ENV_STUDIO_URL: self.url,
                          ENV_STUDIO_TOKEN: "token-salah-rahasia"}):
            r = probe_remote("Zero-Cost Studio MCP",
                             ENV_STUDIO_URL, ENV_STUDIO_TOKEN)
        self.assertEqual(r["status"], "GAGAL")
        self.assertIn("401", r["detail"])
        self.assertNotIn("token-salah-rahasia", json.dumps(r))

    def test_url_http_non_loopback_ditolak(self):
        ok, msg = validate_url("http://vps.contoh.invalid/mcp")
        self.assertFalse(ok)
        self.assertIn("https", msg)
        with self._env(**{ENV_VERITY_URL: "http://vps.contoh.invalid/mcp"}):
            r = probe_remote("Verity MCP", ENV_VERITY_URL, ENV_VERITY_TOKEN)
        self.assertEqual(r["status"], "URL DITOLAK")

    def test_url_berkredensial_dan_skema_lain_ditolak(self):
        for url in ("https://user:pass@vps.contoh.invalid/mcp",
                    "ftp://vps.contoh.invalid/mcp",
                    "https://vps.contoh.invalid/mcp#frag"):
            ok, _ = validate_url(url)
            self.assertFalse(ok, url)
        ok, _ = validate_url("https://vps.contoh.invalid/mcp")
        self.assertTrue(ok)
        ok, _ = validate_url("http://localhost:8100/mcp")
        self.assertTrue(ok)

    def test_server_mati_gagal_jujur(self):
        with self._env(**{ENV_VERITY_URL: "http://127.0.0.1:9/mcp",
                          ENV_VERITY_TOKEN: TOKEN}):
            r = probe_remote("Verity MCP", ENV_VERITY_URL, ENV_VERITY_TOKEN)
        self.assertEqual(r["status"], "GAGAL")
        self.assertFalse(r["ok"])
        self.assertNotIn(TOKEN, json.dumps(r))

    def test_timeout_gagal_jujur(self):
        FixtureMcpHandler.mode = "slow"
        with self._env(**{ENV_STUDIO_URL: self.url,
                          ENV_STUDIO_TOKEN: TOKEN, ENV_TIMEOUT: "1"}):
            r = probe_remote("Zero-Cost Studio MCP",
                             ENV_STUDIO_URL, ENV_STUDIO_TOKEN)
        self.assertEqual(r["status"], "GAGAL")
        self.assertIn("timeout", r["detail"])

    def test_redirect_tidak_diikuti(self):
        FixtureMcpHandler.mode = "redirect"
        with self._env(**{ENV_STUDIO_URL: self.url,
                          ENV_STUDIO_TOKEN: TOKEN}):
            r = probe_remote("Zero-Cost Studio MCP",
                             ENV_STUDIO_URL, ENV_STUDIO_TOKEN)
        self.assertEqual(r["status"], "GAGAL")
        self.assertIn("redirect ditolak", r["detail"])

    def test_policy_remote_fixture_dan_belum_terkonfigurasi(self):
        with self._env():
            r = call_remote_studio_policy("verity_health", {})
        self.assertEqual(r["status"], "NOT VERIFIED")
        self.assertEqual(r["source"], "remote VPS")
        with self._env(**{ENV_STUDIO_URL: self.url,
                          ENV_STUDIO_TOKEN: TOKEN}):
            r = call_remote_studio_policy("verity_health", {})
        self.assertTrue(r["ok"])
        self.assertEqual(r["source"], "remote VPS")
        self.assertEqual(r["policy"]["decision"], "ALLOW")
        self.assertNotIn(TOKEN, json.dumps(r))


if __name__ == "__main__":
    unittest.main()
