# Tes ketahanan task engine + scheduler (23 Des 2026).
# Skenario: tick bersamaan, antre WIP/inferensi scheduler, cancel
# tengah proses, retry idempoten, restart tengah antrean, worker
# dibunuh tengah proses, dua proses state sama, state korup,
# status API vs disk sesudah restart.
import json
import multiprocessing as mp
import os
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["WEBAPP_SCHEDULER"] = "0"

from webapp import schedules as sched  # noqa: E402
from webapp import workers as workers_mod  # noqa: E402
from webapp.features import load_state  # noqa: E402

SLOT = 1798000000  # epoch tetap; jam tick disuntik


def proc_ok(text):
    return {"answer": "ok " + text,
            "meta": {"tier": "T0", "verdict": "DIIZINKAN",
                     "rule_id": "uji", "jalur": "lokal",
                     "policy_decision": "ALLOW"}}


def factory_ok(level):
    return proc_ok


class KetahananTaskTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state_file = Path(self.tmp.name) / "state.json"
        os.environ["WEBAPP_STATE_FILE"] = str(self.state_file)
        workers_mod._KNOWN_RUNNING.clear()
        workers_mod._INFERENCE_ACTIVE.clear()
        sched._INFLIGHT.clear()
        payload = workers_mod.workers_payload()
        self.prod = next(w for w in payload["workers"]
                         if w["name"] == "Produksi")
        self.qc = next(w for w in payload["workers"]
                       if w["name"] == "QC")

    def tearDown(self):
        workers_mod._KNOWN_RUNNING.clear()
        workers_mod._INFERENCE_ACTIVE.clear()
        sched._INFLIGHT.clear()
        self.tmp.cleanup()

    def _task(self, task_id):
        payload = workers_mod.workers_payload()
        return next(t for t in payload["tasks"] if t["id"] == task_id)

    def _disk_task(self, task_id):
        data = json.loads(self.state_file.read_text(encoding="utf-8"))
        return next(t for t in data["orchestrator"]["tasks"]
                    if t["id"] == task_id)

    def _fill_wip(self):
        return [workers_mod.assign_task(
            self.prod["id"], "cek health pengisi %d" % i)["task"]["id"]
            for i in range(3)]

    def _schedule(self, name, worker_id, slot=SLOT):
        return sched.create_schedule({
            "name": name, "task": "cek health terjadwal",
            "worker_id": worker_id, "start_at": slot,
            "pattern": "sekali", "enabled": True},
            now=slot - 60)["schedule"]

    def _mine(self, results, schedule_id):
        return [r for r in results
                if r.get("run", {}).get("schedule_id") == schedule_id]

    # --- tick bersamaan: dedup atomik ---
    def test_tick_bersamaan_satu_eksekusi(self):
        schedule = self._schedule("Bersamaan", "orchestrator")
        calls, started, release = [], threading.Event(), threading.Event()

        def slow_factory(level):
            def proc(text):
                calls.append(text)
                started.set()
                release.wait(5)
                return proc_ok(text)
            return proc

        results = []
        t1 = threading.Thread(target=lambda: results.append(
            sched.tick_schedules(slow_factory, now=SLOT + 1)))
        t2 = threading.Thread(target=lambda: results.append(
            sched.tick_schedules(slow_factory, now=SLOT + 1)))
        t1.start()
        self.assertTrue(started.wait(2))
        t2.start()
        time.sleep(0.3)
        release.set()
        t1.join(5)
        t2.join(5)
        self.assertEqual(len(calls), 1)  # bukan 2x eksekusi slot sama
        runs = [r for r in sched.schedules_payload()["runs"]
                if r["schedule_id"] == schedule["id"]]
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["status"], "PASS")
        self.assertTrue(runs[0]["final"])

    # --- scheduler antre WIP: menunggu, bukan orphan/BLOCKED final ---
    def test_scheduler_wip_penuh_menunggu_lalu_pass(self):
        fillers = self._fill_wip()
        schedule = self._schedule("WipPenuh", self.prod["id"])
        mine = self._mine(sched.tick_schedules(factory_ok, now=SLOT + 1),
                          schedule["id"])
        self.assertEqual(len(mine), 1)
        self.assertEqual(mine[0]["run"]["status"], "BLOCKED")
        self.assertFalse(mine[0]["run"]["final"])  # non-final: menunggu
        self.assertTrue(mine[0]["waiting_queue"])
        task_id = mine[0]["run"]["task_id"]
        self.assertEqual(self._task(task_id)["state"], "queued")
        # Poll saat masih penuh: tidak menggandakan catatan antre.
        mine = self._mine(sched.tick_schedules(factory_ok, now=SLOT + 7),
                          schedule["id"])
        self.assertEqual(len(mine), 1)
        runs = [r for r in sched.schedules_payload()["runs"]
                if r["schedule_id"] == schedule["id"]]
        self.assertEqual(len(runs), 1)
        # Bebaskan slot: tugas terpromosi, tick berikut memprosesnya.
        workers_mod.process_task(fillers[0], proc_ok)
        self.assertEqual(self._task(task_id)["state"], "running")
        mine = self._mine(sched.tick_schedules(factory_ok, now=SLOT + 13),
                          schedule["id"])
        self.assertEqual(mine[0]["run"]["status"], "PASS")
        self.assertTrue(mine[0]["run"]["final"])
        self.assertEqual(self._task(task_id)["state"], "review")
        self.assertEqual(self._disk_task(task_id)["state"], "review")

    # --- scheduler antre inferensi ---
    def test_scheduler_inferensi_sibuk_menunggu_lalu_pass(self):
        first = workers_mod.assign_task(
            self.prod["id"], "cek health pertama")["task"]["id"]
        started, release = threading.Event(), threading.Event()

        def slow(text):
            started.set()
            release.wait(5)
            return proc_ok(text)

        th = threading.Thread(
            target=lambda: workers_mod.process_task(first, slow))
        th.start()
        self.assertTrue(started.wait(2))
        schedule = self._schedule("InferensiSibuk", self.prod["id"])
        mine = self._mine(sched.tick_schedules(factory_ok, now=SLOT + 1),
                          schedule["id"])
        self.assertFalse(mine[0]["run"]["final"])
        task_id = mine[0]["run"]["task_id"]
        self.assertEqual(self._task(task_id)["waiting_for"],
                         "inferensi lokal bebas")
        release.set()
        th.join(5)
        # Inferensi bebas: antre terpromosi running, tick memproses.
        self.assertEqual(self._task(task_id)["state"], "running")
        mine = self._mine(sched.tick_schedules(factory_ok, now=SLOT + 7),
                          schedule["id"])
        self.assertEqual(mine[0]["run"]["status"], "PASS")
        self.assertEqual(self._task(task_id)["state"], "review")

    def test_inferensi_antre_manual_terpromosi_dan_bisa_diproses(self):
        a = workers_mod.assign_task(self.prod["id"], "cek health a")
        b = workers_mod.assign_task(self.prod["id"], "cek health b")
        started, release = threading.Event(), threading.Event()

        def slow(text):
            started.set()
            release.wait(5)
            return proc_ok(text)

        th = threading.Thread(target=lambda: workers_mod.process_task(
            a["task"]["id"], slow))
        th.start()
        self.assertTrue(started.wait(2))
        second = workers_mod.process_task(b["task"]["id"], proc_ok)
        self.assertTrue(second["inference_queued"])
        release.set()
        th.join(5)
        self.assertEqual(self._task(b["task"]["id"])["state"], "running")
        done = workers_mod.process_task(b["task"]["id"], proc_ok)
        self.assertTrue(done["ok"])
        self.assertEqual(done["task"]["state"], "review")

    # --- cancel/transisi tengah proses: operator menang ---
    def test_cancel_tengah_proses_hasil_dibuang(self):
        task_id = workers_mod.assign_task(
            self.prod["id"], "cek health cancel")["task"]["id"]
        started, release, out = (threading.Event(), threading.Event(), {})

        def slow(text):
            started.set()
            release.wait(5)
            return proc_ok(text)

        th = threading.Thread(target=lambda: out.update(
            r=workers_mod.process_task(task_id, slow)))
        th.start()
        self.assertTrue(started.wait(2))
        workers_mod.cancel_task(task_id)
        release.set()
        th.join(5)
        self.assertFalse(out["r"]["ok"])
        self.assertTrue(out["r"]["superseded"])
        self.assertTrue(out["r"]["canceled"])
        self.assertEqual(self._task(task_id)["state"], "canceled")
        self.assertEqual(self._disk_task(task_id)["state"], "canceled")
        self.assertIsNone(self._disk_task(task_id)["handoff"])

    def test_scheduler_cancel_tengah_proses_tidak_diretry(self):
        schedule = self._schedule("CancelSched", self.prod["id"])
        calls = []

        def canceling_factory(level):
            def proc(text):
                calls.append(text)
                state = load_state()
                task = next(t for t in state["orchestrator"]["tasks"]
                            if str(t.get("idempotency_key") or "")
                            .startswith("jadwal:"))
                workers_mod.cancel_task(task["id"])
                return proc_ok(text)
            return proc

        mine = self._mine(
            sched.tick_schedules(canceling_factory, now=SLOT + 1),
            schedule["id"])
        self.assertEqual(mine[0]["run"]["status"], "BLOCKED")
        self.assertTrue(mine[0]["run"]["final"])  # bukan retry
        self.assertEqual(
            self._mine(sched.tick_schedules(canceling_factory,
                                            now=SLOT + 999),
                       schedule["id"]), [])
        self.assertEqual(len(calls), 1)

    # --- retry idempoten ---
    def test_assign_idempoten_bersamaan_satu_tugas(self):
        results = []
        threads = [threading.Thread(target=lambda: results.append(
            workers_mod.assign_task(self.prod["id"], "cek health sama",
                                    idempotency_key="kunci-sama")))
                   for _ in range(10)]
        [t.start() for t in threads]
        [t.join(5) for t in threads]
        self.assertEqual(len({r["task"]["id"] for r in results}), 1)
        data = json.loads(self.state_file.read_text(encoding="utf-8"))
        same = [t for t in data["orchestrator"]["tasks"]
                if t.get("idempotency_key") == "kunci-sama"]
        self.assertEqual(len(same), 1)

    def test_worker_gagal_retry_antre_lalu_diklaim_ulang(self):
        task_id = workers_mod.assign_task(
            self.prod["id"], "cek health gagal",
            idempotency_key="retry-1")["task"]["id"]

        def failing(text):
            raise RuntimeError("gagal uji")

        failed = workers_mod.process_task(task_id, failing)
        self.assertFalse(failed["ok"])
        task = self._task(task_id)
        self.assertEqual(task["state"], "queued")  # slot tidak ditahan
        self.assertEqual(task["retry_count"], 1)
        self.assertIn("retry", task["waiting_for"])
        # Slot bebas dipakai tugas lain; retry diklaim saat diproses.
        retried = workers_mod.process_task(task_id, proc_ok)
        self.assertTrue(retried["ok"])
        self.assertEqual(retried["task"]["state"], "review")
        self.assertEqual(retried["task"]["retry_count"], 1)

    def test_scheduler_retry_worker_gagal_dua_kali_lalu_pass(self):
        schedule = self._schedule("RetrySched", self.prod["id"])
        calls = []

        def flaky_factory(level):
            def proc(text):
                calls.append(text)
                if len(calls) < 3:
                    raise RuntimeError("gagal uji %d" % len(calls))
                return proc_ok(text)
            return proc

        mine = self._mine(sched.tick_schedules(flaky_factory, now=SLOT),
                          schedule["id"])
        self.assertEqual(mine[0]["run"]["status"], "FAIL")
        self.assertFalse(mine[0]["run"]["final"])
        mine = self._mine(
            sched.tick_schedules(flaky_factory, now=SLOT + 31),
            schedule["id"])
        self.assertEqual(mine[0]["run"]["status"], "FAIL")
        mine = self._mine(
            sched.tick_schedules(flaky_factory, now=SLOT + 31 + 121),
            schedule["id"])
        self.assertEqual(mine[0]["run"]["status"], "PASS")
        self.assertTrue(mine[0]["run"]["final"])
        self.assertEqual(len(calls), 3)
        task = self._task(mine[0]["run"]["task_id"])
        self.assertEqual(task["state"], "review")
        self.assertEqual(task["retry_count"], 2)

    def test_run_now_antre_menunggu_lalu_tick_memproses(self):
        fillers = self._fill_wip()
        schedule = self._schedule("RunNowAntre", self.prod["id"],
                                  slot=SLOT + 86400)
        result = sched.run_now(schedule["id"], factory_ok, now=SLOT)
        self.assertTrue(result["waiting_queue"])
        self.assertFalse(result["run"]["final"])
        task_id = result["run"]["task_id"]
        workers_mod.process_task(fillers[0], proc_ok)
        mine = self._mine(sched.tick_schedules(factory_ok, now=SLOT + 6),
                          schedule["id"])
        self.assertEqual(mine[0]["run"]["status"], "PASS")
        self.assertEqual(mine[0]["run"]["task_id"], task_id)
        current = next(s for s in sched.schedules_payload()["schedules"]
                       if s["id"] == schedule["id"])
        self.assertTrue(current["enabled"])  # manual tidak memajukan slot

    # --- restart tengah antrean / tengah eksekusi ---
    def test_restart_running_blocked_queued_terpromosi(self):
        ids = self._fill_wip()
        queued = workers_mod.assign_task(
            self.prod["id"], "cek health antre")["task"]["id"]
        self.assertEqual(self._task(queued)["state"], "queued")
        workers_mod._KNOWN_RUNNING.clear()  # simulasi proses baru
        recovered = workers_mod.recover_on_startup()
        self.assertTrue(set(ids) <= set(recovered["blocked"]))
        for task_id in ids:
            self.assertEqual(self._task(task_id)["state"], "blocked")
        promoted = self._task(queued)
        self.assertEqual(promoted["state"], "running")  # slot bebas terisi
        self.assertEqual(self._disk_task(queued)["state"], "running")

    def test_scheduler_restart_tengah_eksekusi_retry_tugas_sama(self):
        schedule = self._schedule("RestartSched", self.prod["id"])
        # Eksekusi slot mulai (assign) lalu server mati sebelum process.
        assigned = workers_mod.assign_task(
            self.prod["id"], "cek health terjadwal",
            idempotency_key="jadwal:%s:%d" % (schedule["id"], SLOT))
        task_id = assigned["task"]["id"]
        workers_mod._KNOWN_RUNNING.clear()
        workers_mod.recover_on_startup()
        self.assertEqual(self._task(task_id)["state"], "blocked")
        mine = self._mine(sched.tick_schedules(factory_ok, now=SLOT + 1),
                          schedule["id"])
        self.assertEqual(mine[0]["run"]["status"], "PASS")
        self.assertEqual(mine[0]["run"]["task_id"], task_id)  # tugas sama
        self.assertEqual(self._task(task_id)["state"], "review")
        data = json.loads(self.state_file.read_text(encoding="utf-8"))
        same = [t for t in data["orchestrator"]["tasks"]
                if t.get("idempotency_key")
                == "jadwal:%s:%d" % (schedule["id"], SLOT)]
        self.assertEqual(len(same), 1)

    def test_dependency_terpromosi_sesudah_qc_completed(self):
        a = workers_mod.assign_task(self.prod["id"], "cek health a")
        b = workers_mod.assign_task(
            self.prod["id"], "cek health b",
            depends_on=[a["task"]["id"]])
        self.assertEqual(b["task"]["state"], "queued")
        workers_mod.process_task(a["task"]["id"], proc_ok)
        qc = workers_mod.qc_review(a["task"]["id"], self.qc["id"])
        self.assertEqual(qc["task"]["state"], "completed")
        self.assertIn(b["task"]["id"], qc["promoted"])
        self.assertEqual(self._task(b["task"]["id"])["state"], "running")

    # --- state korup ---
    def test_state_korup_backup_unik_dan_tipe_salah_tidak_crash(self):
        self.state_file.write_text("{korup-A", encoding="utf-8")
        payload = workers_mod.workers_payload()
        self.assertEqual(payload["wip"]["active"], 0)
        self.state_file.write_text("{korup-B-berbeda", encoding="utf-8")
        workers_mod.workers_payload()
        backups = sorted(Path(self.tmp.name).glob("state.json.corrupt-*"))
        contents = {b.read_text(encoding="utf-8") for b in backups}
        self.assertEqual(contents, {"{korup-A", "{korup-B-berbeda"})
        # JSON sah, tipe salah: disanitasi, API tidak crash.
        self.state_file.write_text(json.dumps({
            "orchestrator": {"workers": "rusak", "tasks": "bukan-list",
                             "seeded": True},
            "schedules": "rusak", "schedule_runs": [42]}),
            encoding="utf-8")
        payload = workers_mod.workers_payload()
        self.assertEqual(payload["tasks"], [])
        self.assertEqual(sched.schedules_payload()["schedules"], [])
        self.assertEqual(sched.tick_schedules(factory_ok, now=SLOT), [])

    # --- dua proses state sama: tidak lost-update ---
    def test_dua_proses_assign_tidak_lost_update(self):
        if "fork" not in mp.get_all_start_methods():
            self.skipTest("fork tidak tersedia")
        ctx = mp.get_context("fork")
        barrier = ctx.Barrier(2)
        procs = [ctx.Process(target=_assign_child,
                             args=(n, str(self.state_file), barrier))
                 for n in range(2)]
        [p.start() for p in procs]
        [p.join(30) for p in procs]
        self.assertEqual([p.exitcode for p in procs], [0, 0])
        data = json.loads(self.state_file.read_text(encoding="utf-8"))
        keys = [t.get("idempotency_key")
                for t in data["orchestrator"]["tasks"]
                if str(t.get("idempotency_key") or "").startswith("mp")]
        self.assertEqual(len(keys), 30)
        self.assertEqual(len(set(keys)), 30)

    # --- worker dibunuh tengah proses; API vs disk sesudah restart ---
    def test_worker_dibunuh_restart_api_sama_dengan_disk(self):
        marker = Path(self.tmp.name) / "mulai.txt"
        child = Path(self.tmp.name) / "child.py"
        child.write_text(
            "import os, sys, time\n"
            "sys.path.insert(0, %r)\n"
            "os.environ['WEBAPP_STATE_FILE'] = %r\n"
            "os.environ['WEBAPP_SCHEDULER'] = '0'\n"
            "from webapp import workers as W\n"
            "prod = next(w for w in W.workers_payload()['workers']\n"
            "            if w['name'] == 'Produksi')\n"
            "ids = [W.assign_task(prod['id'], 'cek health k%%d' %% i,\n"
            "       idempotency_key='bunuh-%%d' %% i)['task']['id']\n"
            "       for i in range(4)]\n"
            "def slow(text):\n"
            "    open(%r, 'w').write(ids[0])\n"
            "    time.sleep(60)\n"
            "W.process_task(ids[0], slow)\n"
            % (str(ROOT), str(self.state_file), str(marker)),
            encoding="utf-8")
        proc = subprocess.Popen([sys.executable, str(child)])
        try:
            deadline = time.time() + 15
            while not marker.exists() and time.time() < deadline:
                time.sleep(0.05)
            self.assertTrue(marker.exists(), "child tidak mulai proses")
            first_id = marker.read_text(encoding="utf-8")
            proc.send_signal(signal.SIGKILL)
            proc.wait(10)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(10)
        # Restart server nyata pada state yang sama.
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        env = dict(os.environ, WEBAPP_STATE_FILE=str(self.state_file),
                   WEBAPP_SCHEDULER="0", PYTHONPATH=str(ROOT))
        server = subprocess.Popen(
            [sys.executable, "-c",
             "from webapp.server import make_server;"
             "make_server(port=%d).serve_forever()" % port],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            payload = None
            deadline = time.time() + 15
            while time.time() < deadline:
                try:
                    with urllib.request.urlopen(
                            "http://127.0.0.1:%d/api/tasks" % port,
                            timeout=2) as res:
                        payload = json.loads(res.read().decode())
                    break
                except Exception:
                    time.sleep(0.1)
            self.assertIsNotNone(payload, "server restart tidak menjawab")
        finally:
            server.terminate()
            server.wait(10)
        api = {t["id"]: t["state"] for t in payload["tasks"]}
        data = json.loads(self.state_file.read_text(encoding="utf-8"))
        disk = {t["id"]: t["state"]
                for t in data["orchestrator"]["tasks"]}
        self.assertEqual(api, disk)  # status API == disk
        self.assertEqual(api[first_id], "blocked")  # dibunuh tengah proses
        states = [t["state"] for t in data["orchestrator"]["tasks"]
                  if str(t.get("idempotency_key") or "")
                  .startswith("bunuh-")]
        self.assertEqual(states.count("blocked"), 3)
        self.assertEqual(states.count("running"), 1)  # antre terpromosi


def _assign_child(n, state_file, barrier):
    os.environ["WEBAPP_STATE_FILE"] = state_file
    sys.path.insert(0, str(ROOT))
    from webapp import workers as workers_child
    prod = next(w for w in workers_child.workers_payload()["workers"]
                if w["name"] == "Produksi")
    barrier.wait()
    for i in range(15):
        workers_child.assign_task(
            prod["id"], "cek health mp%d-%d" % (n, i),
            idempotency_key="mp%d-%d" % (n, i))


if __name__ == "__main__":
    unittest.main()
