"""Wiring modul Gemini Neon ke jalur hidup (probe HTTP server nyata).

Fixture berlabel tes: bukan bukti Windows/HP/PC target nyata.
"""
import base64
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("WEBAPP_SCHEDULER", "0")
os.environ.setdefault("WEBAPP_LAN_AUTO_ROTATE", "0")
_TMP = tempfile.TemporaryDirectory()
os.environ["WEBAPP_STATE_FILE"] = str(Path(_TMP.name) / "state.json")

from webapp.lan_token_manager import LanTokenManager  # noqa: E402
from webapp.server import make_server  # noqa: E402


def _req(port, path, body=None, headers=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        "http://127.0.0.1:%d%s" % (port, path), data=data,
        headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            return res.status, json.loads(res.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "{}")


class LanWiringTest(unittest.TestCase):
    def test_ttl_kedaluwarsa_rotasi_grace_via_http(self):
        now = [1000.0]
        manager = LanTokenManager(ttl_seconds=100, grace_seconds=30,
                                  clock=lambda: now[0])
        token = manager.issue()
        server = make_server(port=0, host="0.0.0.0",
                             lan_token_manager=manager)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            status, _ = _req(port, "/api/health",
                             headers={"X-RusaAi-Token": token})
            self.assertEqual(status, 200)
            # Rotasi hanya loopback; token lama sah selama grace.
            status, body = _req(port, "/api/lan/rotate", {},
                                {"X-RusaAi-Token": token})
            self.assertEqual(status, 200)
            self.assertTrue(body["rotated"])
            self.assertNotIn(token, json.dumps(body))
            now[0] += 20  # dalam grace 30 dtk
            status, _ = _req(port, "/api/health",
                             headers={"X-RusaAi-Token": token})
            self.assertEqual(status, 200)
            now[0] += 20  # grace lewat, token baru masih sah
            status, body = _req(port, "/api/health",
                                headers={"X-RusaAi-Token": token})
            self.assertEqual(status, 401)
            self.assertIn("kedaluwarsa", body["error"])
            now[0] += 100  # token baru ikut kedaluwarsa (TTL)
            status, _ = _req(port, "/api/health",
                             headers={"X-RusaAi-Token": token})
            self.assertEqual(status, 401)
        finally:
            server.shutdown()


class AttachmentWiringTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(port=0)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever,
                         daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def _analyze(self, name, raw):
        return _req(self.port, "/api/attachments/analyze", {
            "filename": name,
            "content_b64": base64.b64encode(raw).decode()})

    def test_teks_terbaca(self):
        status, body = self._analyze(
            "catatan.txt", "Halo RusaAi, ini lampiran teks.".encode())
        self.assertEqual(status, 200)
        self.assertEqual(body["status_label"], "terbaca")
        self.assertTrue(body["analysis"]["ok"])
        self.assertIn("Halo RusaAi", body["analysis"]["preview"])

    def test_biner_ditolak_tidak_diklaim_dianalisis(self):
        status, body = self._analyze("palsu.txt", b"\x00\x01\x02\xff" * 50)
        self.assertEqual(status, 200)
        self.assertEqual(body["status_label"], "ditolak")
        self.assertFalse(body["analysis"]["ok"])
        self.assertIn("TIDAK dianalisis", body["note"])

    def test_teks_panjang_terpotong(self):
        status, body = self._analyze(
            "panjang.txt", ("kata " * 6000).encode())
        self.assertEqual(status, 200)
        self.assertEqual(body["status_label"], "terpotong")
        self.assertTrue(body["analysis"]["truncated"])


class ClaimSupportWiringTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(port=0)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever,
                         daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_dukungan_isi_penanda_bukan_label(self):
        from webapp.features import load_state, save_state
        state = load_state()
        state["projects"] = [{
            "id": "prj-fixture", "name": "Fixture", "instructions": "",
            "context_version": 1, "chats": [], "agents": [],
            "sources": [{"id": "src-fixture1", "name": "fixture.pdf",
                         "kind": "pdf", "status": "terindeks lokal",
                         "pages": ["Tagihan bernilai 1500000 rupiah untuk "
                                   "periode ini."]}]}]
        save_state(state)
        _req(self.port, "/api/big-model/manual/packet", {
            "provider": "gemini", "task": "fixture sitasi",
            "project_id": "prj-fixture"})
        status, body = _req(self.port, "/api/big-model/manual/import", {
            "provider": "gemini", "model": "fixture",
            "answer": "Tagihan bernilai Rp1.500.000 "
                      "[src-fixture1, halaman 1].",
            "project_id": "prj-fixture"})
        self.assertEqual(status, 200)
        validation = body["import"]["citation_validation"]
        self.assertEqual(validation["status"], "terverifikasi")
        cit = validation["citations"][0]
        self.assertIn("dukungan_isi", cit)
        self.assertEqual(cit["dukungan_isi"]["verdict"], "didukung")
        # Klaim angka salah: sitasi tetap terverifikasi ID+halaman,
        # tetapi dukungan isi menandai tidak didukung.
        _req(self.port, "/api/big-model/manual/packet", {
            "provider": "gemini", "task": "fixture sitasi salah",
            "project_id": "prj-fixture"})
        status, body = _req(self.port, "/api/big-model/manual/import", {
            "provider": "gemini", "model": "fixture",
            "answer": "Tagihan bernilai Rp9.999.999 "
                      "[src-fixture1, halaman 1].",
            "project_id": "prj-fixture"})
        cit = body["import"]["citation_validation"]["citations"][0]
        self.assertEqual(cit["status"], "terverifikasi")
        self.assertNotEqual(cit["dukungan_isi"]["verdict"], "didukung")


class CrossProcessLockWiringTest(unittest.TestCase):
    def test_tanpa_fcntl_pakai_kunci_file(self):
        from webapp import features
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state.json"
            with mock.patch.dict(os.environ,
                                 {"WEBAPP_STATE_FILE": str(state)}), \
                    mock.patch.object(features, "fcntl", None):
                with features.state_lock():
                    self.assertTrue(
                        Path(str(state) + ".xlock").exists())
                    with features.state_lock():  # reentrant
                        pass
                self.assertFalse(Path(str(state) + ".xlock").exists())


if __name__ == "__main__":
    unittest.main()
