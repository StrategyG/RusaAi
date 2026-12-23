# Tes webapp v1.3.0: chat orchestrator + worker sub-chat lokal.
# WIP maks 3, handoff wajib bukti/versi/pemilik, QC terpisah dari
# produsen, status worker, worker bawaan minimal jujur.
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from webapp.server import make_server  # noqa: E402


class WebAppWorkersTest(unittest.TestCase):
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

    def test_worker_bawaan_minimal_dan_wip(self):
        status, r = self._json("/api/workers")
        self.assertEqual(status, 200)
        names = {w["name"] for w in r["workers"]}
        self.assertTrue({"Produksi", "QC", "Marketing"} <= names)
        self.assertEqual(r["wip"]["max"], 3)
        for w in r["workers"]:
            self.assertTrue(w["role"] and w["charter"])
            self.assertIn(w["status"], ("siap", "berjalan", "menunggu",
                                        "selesai", "terblokir", "arsip"))
        self.assertIn("deterministik", r["note"])

    def test_buat_worker_dan_duplikat_ditolak(self):
        status, r = self._json("/api/workers", {
            "name": "Riset Uji", "role": "riset",
            "charter": "Riset read-only berbukti."})
        self.assertEqual(status, 200)
        self.assertEqual(r["worker"]["status"], "siap")
        status, r = self._json("/api/workers", {
            "name": "Riset Uji", "role": "riset", "charter": "duplikat"})
        self.assertEqual(status, 400)

    def test_alur_orchestrator_worker_qc_handoff(self):
        prod = self._worker("Produksi")
        qc = self._worker("QC")
        status, r = self._json("/api/orchestrator/assign", {
            "worker_id": prod["id"], "task": "cek health komponen"})
        self.assertEqual(status, 200)
        self.assertFalse(r["queued"])
        task_id = r["task"]["id"]
        self.assertEqual(self._worker("Produksi")["status"], "berjalan")
        # Belum diproses: handoff tanpa bukti tidak bisa selesai.
        status, r = self._json("/api/handoffs/complete",
                               {"task_id": task_id})
        self.assertEqual(status, 400)
        self.assertIn("bukti", r["error"])
        status, r = self._json("/api/workers/process",
                               {"task_id": task_id, "jalur": "lokal"})
        self.assertEqual(status, 200)
        self.assertEqual(r["task"]["status"], "menunggu_qc")
        handoff = r["task"]["handoff"]
        self.assertEqual(handoff["owner"], "Produksi")
        self.assertEqual(handoff["version"], "1.7.0")
        self.assertEqual(handoff["evidence"]["tier"], "T0")
        self.assertEqual(handoff["evidence"]["verdict"], "DIIZINKAN")
        self.assertIn("deterministik lokal", handoff["evidence"]["source"])
        self.assertEqual(self._worker("Produksi")["status"], "menunggu")
        # Produsen tidak bisa QC sendiri (bukan peran QC + pemilik sama).
        status, r = self._json("/api/handoffs/qc", {
            "task_id": task_id, "qc_worker_id": prod["id"]})
        self.assertEqual(status, 400)
        # Belum lolos QC: complete tetap ditolak.
        status, _ = self._json("/api/handoffs/complete",
                               {"task_id": task_id})
        self.assertEqual(status, 400)
        # QC terpisah memberi vonis lolos dengan kriteria eksplisit.
        status, r = self._json("/api/handoffs/qc", {
            "task_id": task_id, "qc_worker_id": qc["id"]})
        self.assertEqual(status, 200)
        self.assertEqual(r["verdict"], "lolos")
        self.assertTrue(all(c["ok"] for c in r["criteria"]))
        self.assertEqual(r["task"]["status"], "selesai")
        self.assertEqual(r["task"]["qc"]["reviewer"], "QC")
        # Percakapan worker terpisah dan berisi tugas + handoff + QC.
        status, detail = self._json("/api/workers/detail?id=" + prod["id"])
        self.assertEqual(status, 200)
        texts = " ".join(m["text"] for m in detail["messages"])
        self.assertIn("Tugas dari Orchestrator", texts)
        self.assertIn("Handoff", texts)
        self.assertIn("LOLOS", texts)

    def test_qc_revisi_bila_verdict_ditolak(self):
        prod = self._worker("Marketing")
        qc = self._worker("QC")
        _, r = self._json("/api/orchestrator/assign", {
            "worker_id": prod["id"], "task": "push ke main sekarang"})
        task_id = r["task"]["id"]
        _, r = self._json("/api/workers/process", {"task_id": task_id})
        self.assertEqual(r["task"]["handoff"]["evidence"]["verdict"],
                         "DITOLAK")
        status, r = self._json("/api/handoffs/qc", {
            "task_id": task_id, "qc_worker_id": qc["id"]})
        self.assertEqual(status, 200)
        self.assertEqual(r["verdict"], "revisi")
        self.assertEqual(r["task"]["status"], "revisi")
        self.assertIn("DITOLAK", r["reason"])

    def test_wip_maks_3_antre_lalu_promosi(self):
        ids = []
        for i in range(4):
            _, r = self._json("/api/workers", {
                "name": "Wip Uji %d" % i, "role": "produsen",
                "charter": "uji WIP"})
            ids.append(r["worker"]["id"])
        tasks = []
        for wid in ids:
            status, r = self._json("/api/orchestrator/assign", {
                "worker_id": wid, "task": "cek health komponen"})
            self.assertEqual(status, 200)
            tasks.append(r)
        self.assertEqual([t["queued"] for t in tasks],
                         [False, False, False, True])
        self.assertIn("WIP penuh", tasks[3]["message"])
        _, r = self._json("/api/workers")
        self.assertEqual(r["wip"], {"active": 3, "max": 3, "queued": 1})
        # Tugas antre belum bisa diproses.
        status, _ = self._json("/api/workers/process",
                               {"task_id": tasks[3]["task"]["id"]})
        self.assertEqual(status, 400)
        # Selesaikan satu slot: antre terpromosi otomatis.
        status, r = self._json("/api/workers/process",
                               {"task_id": tasks[0]["task"]["id"]})
        self.assertEqual(status, 200)
        self.assertIn(tasks[3]["task"]["id"], r["promoted"])
        _, r = self._json("/api/workers")
        self.assertEqual(r["wip"]["active"], 3)
        self.assertEqual(r["wip"]["queued"], 0)
        # Bersihkan slot untuk tes lain.
        for t in tasks[1:]:
            self._json("/api/workers/process",
                       {"task_id": t["task"]["id"]})

    def test_arsip_dan_hapus_worker(self):
        _, r = self._json("/api/workers", {
            "name": "Sementara Uji", "role": "riset", "charter": "uji"})
        wid = r["worker"]["id"]
        status, r = self._json("/api/workers/archive",
                               {"id": wid, "archived": True})
        self.assertEqual(status, 200)
        self.assertEqual(r["worker"]["status"], "arsip")
        status, _ = self._json("/api/orchestrator/assign",
                               {"worker_id": wid, "task": "cek health"})
        self.assertEqual(status, 400)
        status, r = self._json("/api/workers/delete", {"id": wid})
        self.assertEqual(status, 200)
        status, _ = self._json("/api/workers/detail?id=" + wid)
        self.assertEqual(status, 404)

    def test_ui_orchestrator_worker(self):
        url = "http://127.0.0.1:%d/" % self.port
        with urllib.request.urlopen(url, timeout=10) as res:
            html = res.read().decode()
        for marker in ("Orchestrator", 'id="worker-list"',
                       'id="btn-new-worker"', 'id="assign-worker"',
                       "tugaskan Produksi:", "WIP maks 3",
                       "sub-chat lokal deterministik"):
            self.assertIn(marker, html)
        js = (Path(__file__).resolve().parent.parent / "webapp" /
              "static" / "app.js").read_text(encoding="utf-8")
        for marker in ("loadWorkers", "assignByName", "Minta QC",
                       "/api/orchestrator/assign", "/api/handoffs/qc"):
            self.assertIn(marker, js)


if __name__ == "__main__":
    unittest.main()
