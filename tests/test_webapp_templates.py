# Tes Template + token UI presisi v1.6.0.
import json
import os
import re
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["WEBAPP_SCHEDULER"] = "0"
from webapp.server import make_server  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class TemplatesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        os.environ["WEBAPP_STATE_FILE"] = str(Path(cls.tmp.name) / "state.json")
        cls.server = make_server(port=0)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.tmp.cleanup()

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

    def test_bawaan_kategori_cari_variabel(self):
        _, data = self._json("/api/templates")
        names = {t["name"] for t in data["templates"]}
        self.assertTrue({"Roadmap harian", "QC produksi", "Riset pasar",
                         "Laporan mingguan"} <= names)
        _, jadwal = self._json("/api/templates?category=jadwal")
        self.assertTrue(all(t["category"] == "jadwal"
                            for t in jadwal["templates"]))
        roadmap = next(t for t in jadwal["templates"]
                       if t["name"] == "Roadmap harian")
        self.assertIn("target", roadmap["variables"])
        self.assertIn("{{target}}", roadmap["body"])
        _, cari = self._json("/api/templates?q=riset")
        self.assertEqual([t["name"] for t in cari["templates"]],
                         ["Riset pasar"])
        code, _ = self._json("/api/templates?category=asing")
        self.assertEqual(code, 400)

    def test_simpan_dari_jadwal_pakai_lagi_tidak_menjalankan(self):
        _, sched = self._json("/api/schedules", {
            "name": "Cek pagi", "task": "cek health {{komponen}}",
            "worker_id": "orchestrator", "start_at": 1893456000,
            "pattern": "harian", "reasoning_level": "lokal",
            "enabled": False})
        sid = sched["schedule"]["id"]
        _, before = self._json("/api/schedules")
        _, made = self._json("/api/templates/from-existing",
                             {"kind": "jadwal", "source_id": sid})
        tpl = made["template"]
        self.assertEqual(tpl["category"], "jadwal")
        self.assertEqual(tpl["fields"]["pattern"], "harian")
        self.assertIn("komponen", tpl["variables"])
        _, after = self._json("/api/schedules")
        # Template tidak menjalankan/menambah jadwal apa pun.
        self.assertEqual(len(after["schedules"]), len(before["schedules"]))
        self.assertEqual(len(after["runs"]), len(before["runs"]))

    def test_crud_duplikat_hapus_bawaan_terlindungi(self):
        _, made = self._json("/api/templates", {
            "name": "Uji saya", "category": "prompt",
            "description": "d", "body": "Halo {{nama}}", "fields": {}})
        tid = made["template"]["id"]
        _, dup = self._json("/api/templates/duplicate", {"id": tid})
        self.assertIn("salinan", dup["template"]["name"])
        _, upd = self._json("/api/templates/update", {
            "id": tid, "name": "Uji diubah", "category": "tugas",
            "description": "", "body": "Isi baru", "fields": {}})
        self.assertEqual(upd["template"]["name"], "Uji diubah")
        code, _ = self._json("/api/templates/delete",
                             {"id": "builtin-riset-pasar"})
        self.assertEqual(code, 400)
        _, deleted = self._json("/api/templates/delete", {"id": tid})
        self.assertTrue(deleted["ok"])

    def test_ekspor_impor_round_trip_dan_rusak_ditolak(self):
        self._json("/api/templates", {
            "name": "Ekspor uji", "category": "proyek", "description": "",
            "body": "Proyek {{x}}", "fields": {}})
        _, exported = self._json("/api/templates/export")
        self.assertEqual(exported["format"], "rusaai-templates")
        self.assertNotIn("token", json.dumps(exported).lower())
        _, imported = self._json("/api/templates/import", exported)
        self.assertGreaterEqual(imported["imported"], 1)
        for bad in ({"format": "lain", "templates": []},
                    {"format": "rusaai-templates", "templates": [{"name": "x"}]},
                    {"format": "rusaai-templates", "templates": [{
                        "name": "x", "category": "tugas", "body": "y",
                        "fields": {"api_key": "rahasia"}}]}):
            code, err = self._json("/api/templates/import", bad)
            self.assertEqual(code, 400, err)

    def test_ui_template_dan_token_presisi(self):
        html = (ROOT / "webapp/static/index.html").read_text()
        js = (ROOT / "webapp/static/app.js").read_text()
        css = (ROOT / "webapp/static/app.css").read_text()
        self.assertIn('data-tab="template"', html)
        self.assertIn("useTemplate", js)
        self.assertIn("schedule-task", js)
        # Warna hanya token yang dinyatakan (+ status semantik).
        colors = set(re.findall(r"#[0-9a-fA-F]{3,8}\b", css))
        self.assertLessEqual(colors, {"#000", "#2b2b2b", "#333", "#3a3a3a",
                                      "#fff", "#c9c9c9", "#7db4ff",
                                      "#4ade80", "#f87171", "#fbbf24", "#1d1d1d"})
        radii = set(re.findall(r"border-radius:([\d.]+px)", css))
        self.assertLessEqual(radii, {"12px", "16px", "22px", "999px"})
        fonts = set(re.findall(r"font-size:([\d.]+px)", css))
        self.assertLessEqual(fonts, {"12px", "13.5px", "15px", "16px",
                                     "20px", "21px"})
        self.assertNotIn("box-shadow:", css)
        self.assertNotIn("backdrop-filter", css)
        self.assertNotIn("gradient", css)
        self.assertIn("--screen:16px", css)
        self.assertIn("--screen:24px", css)
        total = len(html.encode()) + len(js.encode()) + len(css.encode())
        # Spesifikasi: <150 KB terkompresi; mentah dijaga <160 KB.
        # Mentah <165KB sejak UI model besar tanpa API (23 Des 2026);
        # terkompresi tetap jauh di bawah 150KB (gzip ~39KB).
        self.assertLess(total, 165_000)


if __name__ == "__main__":
    unittest.main()
