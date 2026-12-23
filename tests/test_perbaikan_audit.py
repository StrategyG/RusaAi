"""Regresi temuan audit backend 23 Des 2026 (P0/P1)."""
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("WEBAPP_SCHEDULER", "0")
_TMP = tempfile.TemporaryDirectory()
os.environ["WEBAPP_STATE_FILE"] = str(Path(_TMP.name) / "state.json")


class AuditTanpaFcntlTest(unittest.TestCase):
    def test_audit_jalan_tanpa_fcntl(self):
        from rusa_ai import audit
        with tempfile.TemporaryDirectory() as tmp:
            log = audit.AuditLog(os.path.join(tmp, "a.jsonl"))
            with mock.patch.object(audit, "fcntl", None):
                log.record("uji")
                self.assertTrue(log.verify_chain()["ok"])


class SanitizeTest(unittest.TestCase):
    def test_data_url_dan_teks_bebas_utuh(self):
        from webapp.server import _sanitize
        url = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUg=="
        self.assertEqual(_sanitize({"preview": url})["preview"], url)
        self.assertEqual(_sanitize("rasio a/b/c tetap"), "rasio a/b/c tetap")
        self.assertNotIn("/home/user", _sanitize("file /home/user/rahasia.txt"))


class JadwalValidasiTest(unittest.TestCase):
    def test_start_at_raksasa_dan_nan_ditolak(self):
        from webapp.schedules import create_schedule, schedules_payload
        before = len(schedules_payload()["schedules"])
        for bad in (99999999999999, float("nan"), float("inf"), -5, "x"):
            with self.assertRaises(ValueError):
                create_schedule({"name": "X", "task": "y",
                                 "worker_id": "orchestrator",
                                 "start_at": bad, "pattern": "sekali"})
        self.assertEqual(len(schedules_payload()["schedules"]), before)


class KonkurensiStateTest(unittest.TestCase):
    def test_20_create_proyek_bersamaan_semua_tersimpan(self):
        # Lewat server nyata: _API_LOCK menyerialkan RMW state.
        import json
        import urllib.request
        from webapp.server import make_server
        server = make_server(port=0)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            def buat(i):
                req = urllib.request.Request(
                    "http://127.0.0.1:%d/api/projects" % port,
                    data=json.dumps({"name": "P%d" % i}).encode(),
                    headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=15) as res:
                    return res.status
            threads = [threading.Thread(target=buat, args=(i,))
                       for i in range(20)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            req = urllib.request.Request(
                "http://127.0.0.1:%d/api/projects" % port)
            with urllib.request.urlopen(req, timeout=15) as res:
                projects = json.loads(res.read())["projects"]
            names = {p["name"] for p in projects}
            self.assertTrue(all("P%d" % i in names for i in range(20)),
                            names)
        finally:
            server.shutdown()


class HostCheckTest(unittest.TestCase):
    def test_host_asing_403(self):
        import http.client
        from webapp.server import make_server
        server = make_server(port=0)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("GET", "/api/health",
                         headers={"Host": "jahat.example.com"})
            self.assertEqual(conn.getresponse().status, 403)
            conn2 = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn2.request("GET", "/api/health")
            self.assertEqual(conn2.getresponse().status, 200)
        finally:
            server.shutdown()


class FlowTtlTest(unittest.TestCase):
    def test_probe_basi_tidak_premium(self):
        import time
        from webapp import flow
        from webapp.features import load_state, save_state
        state = load_state()
        state["flow_mode"] = "flow"
        state["flow_last_probe"] = {"at": int(time.time()) - 86400,
                                    "vps_status": "TERHUBUNG",
                                    "both_ok": True}
        save_state(state)
        label = flow.flow_chat_label()
        self.assertFalse(label["premium_active"])
        self.assertEqual(label["degradation"], "partial_or_blocked")
        state["flow_mode"] = "lokal"
        save_state(state)


class BackupSidecarTest(unittest.TestCase):
    def test_restore_tanpa_sidecar_ditolak(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state.json"
            state.write_text('{"plugins":{},"skills":{}}')
            backup = Path(tmp) / "bk.json"
            backup.write_text('{"plugins":{},"skills":{}}')
            proc = subprocess.run(
                [sys.executable, str(ROOT / "scripts/backup_state.py"),
                 "restore", "--backup", str(backup),
                 "--state", str(state), "--force"],
                capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("sidecar", proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
