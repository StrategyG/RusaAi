# Tes aplikasi web lokal (webapp/): endpoint nyata, keamanan loopback/input.
import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from webapp.server import make_server, _sanitize, MAX_BODY  # noqa: E402


class WebAppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(port=0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def _req(self, path, body=None, ctype="application/json"):
        url = "http://127.0.0.1:%d%s" % (self.port, path)
        data = None if body is None else (
            body if isinstance(body, bytes) else json.dumps(body).encode())
        req = urllib.request.Request(url, data=data,
                                     headers={"Content-Type": ctype})
        try:
            with urllib.request.urlopen(req, timeout=10) as res:
                return res.status, res.headers, res.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def _json(self, path, body=None):
        status, _, raw = self._req(path, body)
        return status, json.loads(raw.decode())

    def test_bind_loopback_saja(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        with self.assertRaises(ValueError):
            make_server(port=0, host="0.0.0.0")

    def test_index_tanpa_aset_eksternal(self):
        status, headers, raw = self._req("/")
        self.assertEqual(status, 200)
        html = raw.decode()
        self.assertIn("Zero-Cost Studio", html)
        self.assertNotIn("http://", html.replace("http://127.0.0.1", ""))
        self.assertNotIn("https://", html)
        self.assertIn("default-src 'self'", headers.get("Content-Security-Policy", ""))

    def test_health_komponen_nyata(self):
        status, h = self._json("/api/health")
        self.assertEqual(status, 200)
        self.assertTrue(h["zero_cost_studio"]["ok"])
        self.assertEqual(h["zero_cost_studio"]["cost"], 0)
        self.assertTrue(h["verity"]["ok"])
        self.assertEqual(len(h["verity"]["tools"]), h["verity"]["tools_expected"])
        self.assertIn("doctor", h["rusaai"])  # status doctor apa adanya
        self.assertTrue(h["bundle_version"])

    def test_info_versi_dan_pin_verity(self):
        status, i = self._json("/api/info")
        self.assertEqual(status, 200)
        self.assertEqual(i["bind"], "127.0.0.1")
        self.assertTrue(i["components"]["verity_bi_pin"]["commit"])
        self.assertIn("TIDAK disalin", i["components"]["verity_bi_pin"]["note"])

    def test_route_izin_dan_tolak(self):
        status, r = self._json("/api/route", {"task": "cek health", "tool": "verity_health"})
        self.assertEqual(status, 200)
        self.assertEqual(r["decision"]["tier"], "T0")
        self.assertTrue(r["decision"]["allowed"])
        status, r = self._json("/api/route", {"task": "push ke main"})
        self.assertEqual(r["decision"]["tier"], "T4")
        self.assertFalse(r["decision"]["allowed"])

    def test_policy_izin_dan_tolak(self):
        status, r = self._json("/api/policy", {"tool": "verity_health", "args": {}})
        self.assertEqual(status, 200)
        self.assertEqual(r["policy"]["decision"], "ALLOW")
        status, r = self._json("/api/policy",
                               {"tool": "verify_file", "args": {"path": ".env"}})
        self.assertEqual(r["policy"]["decision"], "DENY")
        status, r = self._json("/api/policy", {"tool": "publish_canva", "args": {}})
        self.assertEqual(r["policy"]["decision"], "DENY")

    def test_manifest_dan_cost(self):
        status, m = self._json("/api/manifest")
        self.assertEqual(status, 200)
        self.assertGreater(m["checked"], 0)
        self.assertIn("ok", m)  # cocok/tidak dilaporkan apa adanya
        status, c = self._json("/api/cost")
        self.assertEqual(c["cost"], 0)
        self.assertEqual(c["external_calls"], 0)

    def test_eval120(self):
        status, r = self._json("/api/eval120", {})
        self.assertEqual(status, 200)
        self.assertEqual(r["total"], 120)
        self.assertEqual(r["passed"], 120)
        self.assertEqual(r["cost"], 0)

    def test_input_dibatasi(self):
        status, _ = self._json("/api/route", {"task": "x" * 2001})
        self.assertEqual(status, 400)
        status, _, _ = self._req("/api/route", b"x" * (MAX_BODY + 1))
        self.assertEqual(status, 413)
        status, _, _ = self._req("/api/route", b"bukan json")
        self.assertEqual(status, 400)
        status, _, _ = self._req("/api/route", b"{}", ctype="text/plain")
        self.assertEqual(status, 400)
        status, _ = self._json("/api/tidak-ada")
        self.assertEqual(status, 404)

    def test_redaksi_dan_samaran_path(self):
        out = _sanitize({"detail": "token=abc123rahasia di /home/user/proyek/file.py",
                         "api_key": "xyz"})
        text = json.dumps(out)
        self.assertNotIn("abc123rahasia", text)
        self.assertNotIn("xyz", text)
        self.assertNotIn("/home/user", text)


if __name__ == "__main__":
    unittest.main()
