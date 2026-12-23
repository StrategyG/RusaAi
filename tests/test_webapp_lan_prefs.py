"""Regresi: mode LAN ber-token, /api/prefs terbatas, label impor jujur."""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("WEBAPP_SCHEDULER", "0")
_TMP = tempfile.TemporaryDirectory()
os.environ["WEBAPP_STATE_FILE"] = str(Path(_TMP.name) / "state.json")

from webapp.server import make_server  # noqa: E402

TOKEN = "token-uji-lan-0123456789abcdef"


class LanAuthTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(port=0, host="0.0.0.0", lan_token=TOKEN)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever,
                         daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def _get(self, path, headers=None):
        req = urllib.request.Request(
            "http://127.0.0.1:%d%s" % (self.port, path),
            headers=headers or {})

        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None

        opener = urllib.request.build_opener(NoRedirect)
        try:
            with opener.open(req, timeout=10) as res:
                return res.status, dict(res.headers), res.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()

    def test_tanpa_token_401(self):
        status, _, body = self._get("/api/health")
        self.assertEqual(status, 401)
        self.assertIn("token akses LAN", body.decode())

    def test_token_salah_401(self):
        status, _, _ = self._get(
            "/api/health", {"X-RusaAi-Token": "salah-salah-salah-salah"})
        self.assertEqual(status, 401)

    def test_header_token_benar_200(self):
        status, _, body = self._get(
            "/api/health", {"X-RusaAi-Token": TOKEN})
        self.assertEqual(status, 200)
        self.assertIn("app_version", json.loads(body))

    def test_url_bertoken_jadi_cookie_httponly(self):
        status, headers, _ = self._get("/?token=" + TOKEN)
        self.assertEqual(status, 303)
        self.assertIn("rusaai_lan=" + TOKEN, headers.get("Set-Cookie", ""))
        self.assertIn("HttpOnly", headers.get("Set-Cookie", ""))
        status, _, _ = self._get(
            "/api/health", {"Cookie": "rusaai_lan=" + TOKEN})
        self.assertEqual(status, 200)

    def test_lan_tanpa_token_ditolak(self):
        with self.assertRaises(ValueError):
            make_server(port=0, host="0.0.0.0")
        with self.assertRaises(ValueError):
            make_server(port=0, host="192.168.1.5", lan_token=TOKEN)


class PrefsDanLabelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(port=0)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever,
                         daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def _json(self, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:%d%s" % (self.port, path), data=data,
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as res:
            return json.loads(res.read().decode())

    def test_prefs_hanya_subset(self):
        prefs = self._json("/api/prefs")["prefs"]
        self.assertLessEqual(set(prefs),
                             {"plugins", "skills", "flow_mode", "ui"})
        self.assertNotIn("orchestrator", prefs)
        self.assertNotIn("projects", prefs)

    def test_label_impor_manual_jujur(self):
        self._json("/api/big-model/manual/packet",
                   {"provider": "claude", "task": "uji label"})
        result = self._json("/api/big-model/manual/import",
                            {"provider": "claude", "model": "fixture",
                             "answer": "jawaban fixture berlabel tes"})
        self.assertEqual(result["provider"]["status"],
                         "impor_manual_terbukti")
        self.assertIn("impor manual terbukti",
                      result["provider"]["status_label"])

    def test_state_rusak_disalin_bukan_dibuang(self):
        import tempfile as _tf
        from unittest import mock
        from webapp import features
        with _tf.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state.json"
            state.write_text("{rusak", encoding="utf-8")
            with mock.patch.dict(os.environ,
                                 {"WEBAPP_STATE_FILE": str(state)}):
                self.assertEqual(features.load_state(),
                                 {"plugins": {}, "skills": {}})
            # Nama backup per-hash isi: state.json.corrupt-<hash>,
            # isi berbeda tidak saling menimpa.
            backups = list(Path(tmp).glob("state.json.corrupt-*"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(), "{rusak")

    def test_manifest_semua_entri_ada(self):
        manifest = (ROOT / "MANIFEST.sha256").read_text().splitlines()
        self.assertGreater(len(manifest), 50)
        for line in manifest:
            rel = line.split(None, 1)[1].strip()
            self.assertTrue((ROOT / rel).is_file(), rel)


if __name__ == "__main__":
    unittest.main()
