# Tes jadwal pengerjaan v1.5.0: mesin backend lokal, jam disuntik.
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ["WEBAPP_SCHEDULER"] = "0"  # tick manual di tes
from webapp import schedules as sched  # noqa: E402
from webapp.server import make_server  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def fake_factory(level):
    return lambda text: {"answer": "ok " + text,
                         "meta": {"tier": "T0", "verdict": "DIIZINKAN",
                                  "rule_id": "uji", "jalur": "lokal",
                                  "policy_decision": "ALLOW"}}


def jakarta_epoch(y, mo, d, h, mi):
    return int(datetime(y, mo, d, h, mi, tzinfo=sched.JAKARTA).timestamp())


class SchedulesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        os.environ["WEBAPP_STATE_FILE"] = str(Path(cls.tmp.name) / "state.json")
        cls.server = make_server(port=0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever,
                                      daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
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

    def test_pola_harian_mingguan_lewat_tengah_malam_jakarta(self):
        start = jakarta_epoch(2026, 12, 23, 23, 30)
        after = jakarta_epoch(2026, 12, 23, 23, 45)
        nxt = sched.compute_next(start, "harian", after)
        self.assertEqual(nxt, jakarta_epoch(2026, 12, 24, 23, 30))
        nxt = sched.compute_next(start, "mingguan", after)
        self.assertEqual(nxt, jakarta_epoch(2026, 12, 30, 23, 30))
        # Slot dini hari: sesudah tengah malam Jakarta tetap jam sama.
        start = jakarta_epoch(2026, 12, 24, 0, 15)
        nxt = sched.compute_next(start, "harian",
                                 jakarta_epoch(2026, 12, 24, 0, 20))
        self.assertEqual(nxt, jakarta_epoch(2026, 12, 25, 0, 15))

    def test_jadwal_jalan_tercatat_dan_restart_tidak_ganda(self):
        _, w = self._json("/api/workers")
        prod = next(x for x in w["workers"] if x["name"] == "Produksi")
        slot = jakarta_epoch(2026, 12, 24, 7, 0)
        created = sched.create_schedule({
            "name": "Cek pagi uji", "task": "cek health komponen",
            "worker_id": prod["id"], "start_at": slot,
            "pattern": "harian", "reasoning_level": "lokal",
            "enabled": True}, now=slot - 3600)
        sid = created["schedule"]["id"]
        self.assertEqual(created["schedule"]["next_run_at"], slot)
        results = sched.tick_schedules(fake_factory, now=slot + 30)
        mine = [r for r in results
                if r.get("run", {}).get("schedule_id") == sid]
        self.assertEqual(len(mine), 1)
        self.assertEqual(mine[0]["run"]["status"], "PASS")
        self.assertTrue(mine[0]["run"]["task_id"])
        self.assertEqual(mine[0]["run"]["evidence"]["tier"], "T0")
        # Tick ulang slot sama (simulasi restart): tidak menggandakan.
        results = sched.tick_schedules(fake_factory, now=slot + 40)
        self.assertEqual([r for r in results
                          if r.get("run", {}).get("schedule_id") == sid],
                         [])
        payload = sched.schedules_payload()
        runs = [r for r in payload["runs"] if r["schedule_id"] == sid]
        self.assertEqual(len(runs), 1)
        schedule = next(s for s in payload["schedules"] if s["id"] == sid)
        self.assertEqual(schedule["next_run_at"],
                         jakarta_epoch(2026, 12, 25, 7, 0))
        self.assertIn("WIB", schedule["next_run_jakarta"])

    def test_jeda_tidak_jalan_terlewat_blocked(self):
        slot = jakarta_epoch(2026, 12, 24, 8, 0)
        paused = sched.create_schedule({
            "name": "Jeda uji", "task": "cek health komponen",
            "worker_id": "orchestrator", "start_at": slot,
            "pattern": "sekali", "enabled": False}, now=slot - 60)
        results = sched.tick_schedules(fake_factory, now=slot + 10)
        self.assertEqual([r for r in results if r.get("run", {})
                          .get("schedule_id") == paused["schedule"]["id"]],
                         [])
        missed = sched.create_schedule({
            "name": "Terlewat uji", "task": "cek health komponen",
            "worker_id": "orchestrator", "start_at": slot,
            "pattern": "harian", "enabled": True}, now=slot - 60)
        # Backend mati 3 hari: catch-up SEKALI slot terbaru saja.
        results = sched.tick_schedules(fake_factory,
                                       now=slot + 3 * 86400 + 3600)
        mine = [r for r in results if r.get("run", {})
                .get("schedule_id") == missed["schedule"]["id"]]
        self.assertEqual(len(mine), 1)
        self.assertEqual(mine[0]["run"]["status"], "PASS")
        self.assertIn("catch-up", mine[0]["run"]["reason"])
        self.assertEqual(mine[0]["run"]["slot_at"], slot + 3 * 86400)
        # Tick ulang tidak menggandakan catch-up.
        results = sched.tick_schedules(fake_factory,
                                       now=slot + 3 * 86400 + 3700)
        self.assertEqual([r for r in results if r.get("run", {})
                          .get("schedule_id") == missed["schedule"]["id"]],
                         [])
        # Laporan autonomus tercatat untuk chat orchestrator.
        payload = sched.schedules_payload()
        self.assertTrue(any("catch-up" in r["text"]
                            for r in payload["reports"]))

    def test_api_buat_ubah_jalankan_sekarang_hapus(self):
        slot = jakarta_epoch(2027, 1, 1, 9, 0)
        status, r = self._json("/api/schedules", {
            "name": "API uji", "task": "cek health komponen",
            "worker_id": "orchestrator", "start_at": slot,
            "pattern": "mingguan", "reasoning_level": "lokal",
            "enabled": True})
        self.assertEqual(status, 200)
        sid = r["schedule"]["id"]
        status, r = self._json("/api/schedules/update",
                               {"id": sid, "name": "API uji diubah",
                                "enabled": False})
        self.assertEqual(status, 200)
        self.assertEqual(r["schedule"]["name"], "API uji diubah")
        self.assertFalse(r["schedule"]["enabled"])
        # Jalankan sekarang memakai processor nyata server (lokal).
        status, r = self._json("/api/schedules/run-now", {"id": sid})
        self.assertEqual(status, 200)
        self.assertEqual(r["run"]["status"], "PASS")
        self.assertEqual(r["run"]["evidence"]["tier"], "T0")
        status, r = self._json("/api/schedules")
        self.assertEqual(r["timezone"], "Asia/Jakarta")
        self.assertIn("AUTONOMUS hanya saat", r["note"])
        status, _ = self._json("/api/schedules/delete", {"id": sid})
        self.assertEqual(status, 200)
        status, _ = self._json("/api/schedules/delete", {"id": sid})
        self.assertEqual(status, 400)

    def test_ui_terjadwal_nyata(self):
        html = (ROOT / "webapp" / "static" / "index.html").read_text(
            encoding="utf-8")
        js = (ROOT / "webapp" / "static" / "app.js").read_text(
            encoding="utf-8")
        self.assertIn('data-go="schedule"', html)
        self.assertIn('id="tab-schedule"', html)
        self.assertIn("Asia/Jakarta", html)
        self.assertIn("tidak berjalan saat PC mati", html)
        self.assertIn("autonomus", html)
        self.assertIn("menunggu persetujuan Anda", html)
        for marker in ("loadSchedules", "Jalankan sekarang", "Jeda",
                       "Lanjutkan", "/api/schedules/run-now",
                       "jakartaEpoch"):
            self.assertIn(marker, js)



    def test_retry_maks_2x_backoff_lalu_berhenti(self):
        slot = jakarta_epoch(2026, 12, 26, 7, 0)
        created = sched.create_schedule({
            "name": "Retry uji", "task": "cek health komponen",
            "worker_id": "orchestrator", "start_at": slot,
            "pattern": "sekali", "enabled": True}, now=slot - 60)
        sid = created["schedule"]["id"]
        calls = []

        def failing(level):
            def proc(text):
                calls.append(text)
                raise RuntimeError("gagal uji")
            return proc

        r = sched.tick_schedules(failing, now=slot)
        self.assertEqual(r[0]["run"]["status"], "FAIL")
        self.assertIn("retry 1/2 dalam 30 detik", r[0]["run"]["reason"])
        self.assertEqual(sched.tick_schedules(failing, now=slot + 10), [])
        r = sched.tick_schedules(failing, now=slot + 31)
        self.assertIn("retry 2/2 dalam 120 detik", r[0]["run"]["reason"])
        r = sched.tick_schedules(failing, now=slot + 31 + 121)
        self.assertEqual(r[0]["run"]["status"], "FAIL")
        self.assertTrue(r[0]["run"]["final"])
        self.assertEqual(len(calls), 3)  # awal + 2 retry, lalu berhenti
        self.assertEqual(sched.tick_schedules(failing, now=slot + 9999), [])
        runs = [x for x in sched.schedules_payload()["runs"]
                if x["schedule_id"] == sid]
        self.assertEqual(len(runs), 3)

    def test_tugas_publish_biaya_blocked_persetujuan(self):
        slot = jakarta_epoch(2026, 12, 27, 7, 0)
        created = sched.create_schedule({
            "name": "Publish uji", "task": "publish video dan bayar iklan",
            "worker_id": "orchestrator", "start_at": slot,
            "pattern": "sekali", "enabled": True}, now=slot - 60)
        calls = []

        def counting(level):
            return lambda text: calls.append(text) or {
                "answer": "ok", "meta": {"verdict": "DIIZINKAN"}}

        results = sched.tick_schedules(counting, now=slot)
        mine = [r for r in results if r.get("run", {})
                .get("schedule_id") == created["schedule"]["id"]]
        self.assertEqual(mine[0]["run"]["status"], "BLOCKED")
        self.assertIn("menunggu persetujuan user", mine[0]["run"]["reason"])
        self.assertEqual(calls, [])  # tidak dieksekusi autonomus


if __name__ == "__main__":
    unittest.main()
