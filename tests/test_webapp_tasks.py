# Tes webapp v1.4.0: task engine terpisah dari chat.
# State machine, idempotensi, dependency, timeout/retry, pemulihan
# restart, QC backend tanpa reviewer = blocked, inferensi maks 1,
# kartu worker P1, label konsekuensi reasoning, paging riwayat 500.
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from webapp import workers as workers_mod  # noqa: E402
from webapp.features import load_state, save_state  # noqa: E402
from webapp.server import make_server  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class WebAppTasksTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        os.environ["WEBAPP_STATE_FILE"] = str(Path(cls.tmp.name) / "state.json")
        for var in ("RUSAAI_VERITY_MCP_URL", "RUSAAI_STUDIO_MCP_URL",
                    "RUSA_BIG_MODEL_URL", "RUSA_BIG_MODEL"):
            os.environ.pop(var, None)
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

    def _worker(self, name):
        _, r = self._json("/api/workers")
        return next(w for w in r["workers"] if w["name"] == name)

    def test_task_engine_fields_dan_transisi(self):
        prod, qc = self._worker("Produksi"), self._worker("QC")
        status, r = self._json("/api/orchestrator/assign", {
            "worker_id": prod["id"], "task": "cek health komponen",
            "timeout_sec": 30, "max_retries": 1,
            "idempotency_key": "uji-engine-1"})
        self.assertEqual(status, 200)
        t = r["task"]
        self.assertEqual(t["state"], "running")
        self.assertEqual(t["owner_id"], prod["id"])
        self.assertEqual(t["timeout_sec"], 30)
        self.assertEqual(t["max_retries"], 1)
        self.assertEqual(t["retry_count"], 0)
        self.assertIsNone(t["parent_id"])
        self.assertEqual(t["depends_on"], [])
        self.assertGreaterEqual(t["version"], 2)
        self.assertEqual([x["to"] for x in t["transitions"]],
                         ["queued", "running"])
        self.assertTrue(all(x["reason"] and x["at"]
                            for x in t["transitions"]))
        # Idempotensi: kunci sama tidak menggandakan tugas.
        status, r2 = self._json("/api/orchestrator/assign", {
            "worker_id": prod["id"], "task": "cek health komponen",
            "idempotency_key": "uji-engine-1"})
        self.assertEqual(status, 200)
        self.assertTrue(r2["deduplicated"])
        self.assertEqual(r2["task"]["id"], t["id"])
        # Transisi tidak sah running -> queued lewat endpoint generik
        # adalah retry (ditolak: bukan failed/blocked).
        status, _ = self._json("/api/tasks/transition",
                               {"task_id": t["id"], "to": "queued"})
        self.assertEqual(status, 400)
        # Proses -> review, QC terpisah -> completed.
        _, r = self._json("/api/workers/process", {"task_id": t["id"]})
        self.assertEqual(r["task"]["state"], "review")
        self.assertIn("QC", r["task"]["waiting_for"])
        _, r = self._json("/api/handoffs/qc", {
            "task_id": t["id"], "qc_worker_id": qc["id"]})
        self.assertEqual(r["task"]["state"], "completed")
        # Terminal: cancel sesudah completed ditolak.
        status, _ = self._json("/api/tasks/cancel", {"task_id": t["id"]})
        self.assertEqual(status, 400)

    def test_dependency_dan_parent(self):
        prod = self._worker("Produksi")
        _, a = self._json("/api/orchestrator/assign", {
            "worker_id": prod["id"], "task": "cek health komponen",
            "idempotency_key": "uji-dep-a"})
        _, b = self._json("/api/orchestrator/assign", {
            "worker_id": prod["id"], "task": "analisis arsitektur",
            "parent_id": a["task"]["id"],
            "depends_on": [a["task"]["id"]],
            "idempotency_key": "uji-dep-b"})
        self.assertEqual(b["task"]["state"], "queued")
        self.assertIn("dependency", b["task"]["waiting_for"])
        self.assertEqual(b["task"]["parent_id"], a["task"]["id"])
        status, _ = self._json("/api/orchestrator/assign", {
            "worker_id": prod["id"], "task": "cek health",
            "depends_on": ["t-tidak-ada"]})
        self.assertEqual(status, 400)
        # Bersihkan: batalkan keduanya (a mungkin sudah running).
        self._json("/api/tasks/cancel", {"task_id": b["task"]["id"]})
        self._json("/api/tasks/cancel", {"task_id": a["task"]["id"]})

    def test_tanpa_reviewer_independen_blocked(self):
        # Arsipkan semua QC aktif, proses produksi -> blocked.
        _, r = self._json("/api/workers")
        qc_ids = [w["id"] for w in r["workers"]
                  if "qc" in w["role"].lower() and not w["archived"]]
        for qid in qc_ids:
            self._json("/api/workers/archive", {"id": qid, "archived": True})
        try:
            prod = self._worker("Marketing")
            _, a = self._json("/api/orchestrator/assign", {
                "worker_id": prod["id"], "task": "cek health komponen",
                "idempotency_key": "uji-noreviewer"})
            _, p = self._json("/api/workers/process",
                              {"task_id": a["task"]["id"]})
            self.assertEqual(p["task"]["state"], "blocked")
            self.assertEqual(p["task"]["waiting_for"],
                             "reviewer QC independen")
            status, err = self._json("/api/handoffs/complete",
                                     {"task_id": a["task"]["id"]})
            self.assertEqual(status, 400)
            self.assertIn("blocked", err["error"])
            task_id = a["task"]["id"]
        finally:
            for qid in qc_ids:
                self._json("/api/workers/archive",
                           {"id": qid, "archived": False})
        # Reviewer kembali: QC bisa menilai tugas blocked itu.
        qc = self._worker("QC")
        status, r = self._json("/api/handoffs/qc", {
            "task_id": task_id, "qc_worker_id": qc["id"]})
        self.assertEqual(status, 200)
        self.assertEqual(r["task"]["state"], "completed")

    def test_timeout_retry_dan_inferensi_maks_1(self):
        prod = self._worker("Produksi")
        slow = workers_mod.assign_task(
            prod["id"], "cek health komponen", timeout_sec=0.01,
            max_retries=0, idempotency_key="uji-timeout")
        result = workers_mod.process_task(
            slow["task"]["id"],
            lambda text: (time.sleep(0.05), {"answer": "x", "meta": {}})[1])
        self.assertFalse(result["ok"])
        self.assertEqual(result["task"]["state"], "failed")
        self.assertIn("timeout", result["task"]["status_reason"])
        # Inferensi maks 1: proses lambat di thread, kedua antre.
        a = workers_mod.assign_task(prod["id"], "cek health komponen",
                                    idempotency_key="uji-inf-a")
        b = workers_mod.assign_task(prod["id"], "cek health komponen",
                                    idempotency_key="uji-inf-b")
        started = threading.Event()

        def slow_processor(text):
            started.set()
            time.sleep(0.4)
            return {"answer": "ok", "meta": {"tier": "T0",
                    "verdict": "DIIZINKAN", "rule_id": "uji",
                    "policy_decision": "ALLOW", "jalur": "lokal"}}

        th = threading.Thread(target=workers_mod.process_task,
                              args=(a["task"]["id"], slow_processor))
        th.start()
        self.assertTrue(started.wait(2))
        second = workers_mod.process_task(b["task"]["id"], slow_processor)
        self.assertTrue(second.get("inference_queued"))
        self.assertEqual(second["task"]["state"], "queued")
        self.assertEqual(second["task"]["waiting_for"],
                         "inferensi lokal bebas")
        th.join(5)
        # Antrean inferensi terlihat transparan di payload.
        _, payload = self._json("/api/tasks")
        self.assertEqual(payload["inference"]["max"], 1)
        self.assertIn("queued", payload["inference"])
        self.assertEqual(payload["engine"]["states"][0], "queued")
        # Bersihkan tugas b.
        self._json("/api/tasks/cancel", {"task_id": b["task"]["id"]})

    def test_pemulihan_restart_running_jadi_blocked(self):
        prod = self._worker("Produksi")
        state = load_state()
        orch = state["orchestrator"]
        orch["tasks"].append({
            "id": "t-restart-uji", "worker_id": prod["id"],
            "worker_name": prod["name"], "task": "cek health komponen",
            "kind": "produksi", "status": "berjalan", "state": "running",
            "created_at": int(time.time()), "started_at": int(time.time()),
            "finished_at": None, "handoff": None, "qc": None})
        save_state(state)
        _, payload = self._json("/api/workers")
        task = next(t for t in payload["tasks"]
                    if t["id"] == "t-restart-uji")
        self.assertEqual(task["state"], "blocked")
        self.assertIn("pemulihan restart", task["status_reason"])
        self.assertIn("retry", task["waiting_for"])

    def test_kartu_worker_p1_dan_label_reasoning(self):
        _, payload = self._json("/api/workers")
        for w in payload["workers"]:
            for field in ("active_task", "status_reason", "waiting_for",
                          "last_evidence", "next_action"):
                self.assertIn(field, w)
        html = (ROOT / "webapp" / "static" / "index.html").read_text(
            encoding="utf-8")
        self.assertIn("data tetap lokal", html)
        self.assertIn("paket teredaksi dikirim ke finishing model besar, "
                      "tanpa akses tool", html)
        self.assertIn("maks 1.024 token", html)
        self.assertIn("maks 4.096 token", html)
        css = (ROOT / "webapp" / "static" / "app.css").read_text(
            encoding="utf-8")
        self.assertNotIn("backdrop-filter", css)
        self.assertNotIn("blur(", css)
        self.assertIn("@media (min-width:901px)", css)
        self.assertIn(".bottom-nav{display:none}", css)

    def test_paging_riwayat_500(self):
        prod = self._worker("Produksi")
        state = load_state()
        worker = next(w for w in state["orchestrator"]["workers"]
                      if w["id"] == prod["id"])
        worker["messages"] = [
            {"role": "worker", "at": 1700000000 + i,
             "text": "pesan fixture %d" % i} for i in range(500)]
        save_state(state)
        t0 = time.perf_counter()
        status, page1 = self._json(
            "/api/workers/detail?id=%s&limit=50&offset=0" % prod["id"])
        first_ms = (time.perf_counter() - t0) * 1000
        self.assertEqual(status, 200)
        self.assertEqual(len(page1["messages"]), 50)
        self.assertEqual(page1["message_total"], 500)
        self.assertTrue(page1["has_more"])
        t0 = time.perf_counter()
        status, page2 = self._json(
            "/api/workers/detail?id=%s&limit=50&offset=50" % prod["id"])
        next_ms = (time.perf_counter() - t0) * 1000
        self.assertEqual(status, 200)
        self.assertEqual(page2["messages"][0]["text"], "pesan fixture 50")
        self.assertLess(first_ms, 500)
        self.assertLess(next_ms, 300)


if __name__ == "__main__":
    unittest.main()
