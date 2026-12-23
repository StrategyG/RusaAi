# Tes Chat Project v1.7.0: proyek, sumber, isolasi, sitasi.
import base64
import gzip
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
os.environ["WEBAPP_SCHEDULER"] = "0"
from webapp.server import make_server  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FAKTA = ("Kode rahasia proyek Zebra adalah KUNCI-UNIK-7341 untuk "
         "membuka gudang utara.")


class ProjectsTest(unittest.TestCase):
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

    def _project_with_source(self):
        _, made = self._json("/api/projects", {
            "name": "Zebra", "instructions": "Jawab ringkas dan sebut sumber."})
        pid = made["project"]["id"]
        _, up = self._json("/api/projects/sources", {
            "project_id": pid, "filename": "../catatan-zebra.txt",
            "content_b64": base64.b64encode(FAKTA.encode()).decode()})
        self.assertEqual(up["source"]["name"], "catatan-zebra.txt")
        self.assertEqual(up["source"]["status"], "terindeks lokal")
        _, chat = self._json("/api/projects/chats",
                             {"project_id": pid, "title": "Tanya sumber"})
        return pid, chat["chat"]["id"], up["source"]["id"]

    def test_chat_proyek_menjawab_dan_menyebut_sumber(self):
        pid, cid, _ = self._project_with_source()
        _, ans = self._json("/api/projects/chat", {
            "project_id": pid, "chat_id": cid,
            "message": "Apa kode rahasia proyek Zebra?"})
        self.assertIn("KUNCI-UNIK-7341", ans["answer"])
        self.assertIn("catatan-zebra.txt", ans["answer"])
        self.assertEqual(ans["sources_used"], ["catatan-zebra.txt"])
        self.assertTrue(ans["instructions_applied"])
        self.assertIn("Jawab ringkas", ans["answer"])
        # Tidak ditemukan: jujur, tidak mengarang.
        _, ans2 = self._json("/api/projects/chat", {
            "project_id": pid, "chat_id": cid,
            "message": "Berapa harga saham antariksa kemarin?"})
        self.assertIn("Tidak ditemukan di sumber proyek", ans2["answer"])

    def test_isolasi_antarproyek_dan_chat_umum(self):
        pid, cid, _ = self._project_with_source()
        _, other = self._json("/api/projects", {"name": "Lain",
                                                "instructions": ""})
        _, ochat = self._json("/api/projects/chats",
                              {"project_id": other["project"]["id"]})
        _, ans = self._json("/api/projects/chat", {
            "project_id": other["project"]["id"],
            "chat_id": ochat["chat"]["id"],
            "message": "Apa kode rahasia proyek Zebra?"})
        self.assertNotIn("KUNCI-UNIK-7341", ans["answer"])
        _, umum = self._json("/api/chat",
                             {"message": "Apa kode rahasia proyek Zebra?"})
        self.assertNotIn("KUNCI-UNIK-7341", umum["answer"])

    def test_hapus_sumber_dan_upload_terlarang(self):
        pid, cid, sid = self._project_with_source()
        code, err = self._json("/api/projects/sources", {
            "project_id": pid, "filename": "jahat.exe",
            "content_b64": base64.b64encode(b"MZ").decode()})
        self.assertEqual(code, 400)
        self.assertIn("ditolak", err["error"])
        big = base64.b64encode(b"x" * (1024 * 1024 + 1)).decode()
        code, err = self._json("/api/projects/sources", {
            "project_id": pid, "filename": "besar.txt",
            "content_b64": big})
        self.assertEqual(code, 400)
        self.assertIn("batas", err["error"])
        self._json("/api/projects/sources/delete",
                   {"project_id": pid, "source_id": sid})
        _, ans = self._json("/api/projects/chat", {
            "project_id": pid, "chat_id": cid,
            "message": "Apa kode rahasia proyek Zebra?"})
        self.assertNotIn("KUNCI-UNIK-7341", ans["answer"])

    def test_pdf_belum_terindeks_gambar_pratinjau_hapus_proyek(self):
        _, made = self._json("/api/projects", {"name": "Dok"})
        pid = made["project"]["id"]
        _, up = self._json("/api/projects/sources", {
            "project_id": pid, "filename": "laporan.pdf",
            "content_b64": base64.b64encode(b"%PDF-1.4 uji").decode()})
        self.assertEqual(up["source"]["status"],
                         "tersimpan, belum terindeks teks")
        _, img = self._json("/api/projects/sources", {
            "project_id": pid, "filename": "foto.png",
            "content_b64": base64.b64encode(b"\x89PNG uji").decode()})
        self.assertTrue(img["source"]["preview"].startswith("data:image/png"))
        self.assertIn("belum dianalisis", img["source"]["note"])
        self._json("/api/projects/delete", {"id": pid})
        code, _ = self._json("/api/projects/detail?id=" + pid)
        self.assertEqual(code, 404)

    def test_agent_dari_kebutuhan_izin_sumber_dan_gerbang(self):
        pid, cid, sid = self._project_with_source()
        _, sug = self._json("/api/projects/agents/suggest", {
            "project_id": pid, "need": "agent QC memeriksa sumber proyek"})
        self.assertIn("USULAN", sug["label"])
        self.assertEqual(sug["suggestion"]["role"], "qc")
        _, agents = self._json("/api/projects/agents?project_id=" + pid)
        self.assertEqual(agents["agents"], [])  # usulan tidak dibuat diam-diam
        _, made = self._json("/api/projects/agents", {
            "project_id": pid, **sug["suggestion"]})
        aid = made["agent"]["id"]
        self.assertEqual(made["agent"]["permission"], "baca_saja")
        self.assertIn(sid, made["agent"]["source_ids"])
        _, run = self._json("/api/projects/agents/assign", {
            "project_id": pid, "agent_id": aid,
            "task": "Apa kode rahasia proyek Zebra?"})
        self.assertIn("KUNCI-UNIK-7341", run["answer"])
        self.assertEqual(run["handoff"]["evidence"][0]["source"],
                         "catatan-zebra.txt")
        self.assertEqual(run["handoff"]["owner"], made["agent"]["name"])
        # Gerbang biaya/publish blocked.
        code, blocked = self._json("/api/projects/agents/assign", {
            "project_id": pid, "agent_id": aid,
            "task": "Publish video dan beli iklan sekarang"})
        self.assertEqual(code, 409)
        self.assertEqual(blocked["status"], "BLOCKED_MENUNGGU_PERSETUJUAN")
        # Simpan template lalu buat lagi dari template.
        _, tpl = self._json("/api/projects/agents/save-template",
                            {"project_id": pid, "agent_id": aid})
        _, again = self._json("/api/projects/agents/from-template", {
            "project_id": pid, "template_id": tpl["template"]["id"]})
        self.assertEqual(again["agent"]["name"], made["agent"]["name"])
        # Nonaktifkan -> penugasan ditolak beralasan.
        self._json("/api/projects/agents/update", {
            "project_id": pid, "agent_id": aid, "enabled": False})
        code, denied = self._json("/api/projects/agents/assign", {
            "project_id": pid, "agent_id": aid, "task": "cek kode zebra"})
        self.assertEqual(code, 409)
        self.assertEqual(denied["status"], "DITOLAK_NONAKTIF")

    def test_agent_tanpa_izin_sumber_tidak_bocor(self):
        pid, cid, sid = self._project_with_source()
        _, made = self._json("/api/projects/agents", {
            "project_id": pid, "name": "Agent Buta", "role": "riset",
            "charter": "Riset tanpa sumber.", "source_ids": []})
        _, run = self._json("/api/projects/agents/assign", {
            "project_id": pid, "agent_id": made["agent"]["id"],
            "task": "Apa kode rahasia proyek Zebra?"})
        self.assertNotIn("KUNCI-UNIK-7341", run["answer"])
        self.assertEqual(run["hits"], [])

    def test_integrasi_antar_chat_keputusan_sitasi_isolasi(self):
        pid, cid_a, sid = self._project_with_source()
        _, dec = self._json("/api/projects/chat", {
            "project_id": pid, "chat_id": cid_a,
            "message": "keputusan: Warna peluncuran Zebra adalah ungu "
                       "metalik KEPUTUSAN-99"})
        self.assertIn("tercatat", dec["answer"])
        v1 = dec["context_version"]
        _, chat_b = self._json("/api/projects/chats",
                               {"project_id": pid, "title": "Chat B"})
        _, ans = self._json("/api/projects/chat", {
            "project_id": pid, "chat_id": chat_b["chat"]["id"],
            "message": "Apa warna peluncuran Zebra menurut keputusan?"})
        self.assertIn("KEPUTUSAN-99", ans["answer"])
        self.assertIn("sitasi chat", ans["answer"])
        self.assertIn(cid_a, ans["answer"])
        # Proyek lain + chat umum tidak tahu.
        _, other = self._json("/api/projects", {"name": "Luar"})
        _, ochat = self._json("/api/projects/chats",
                              {"project_id": other["project"]["id"]})
        _, ans2 = self._json("/api/projects/chat", {
            "project_id": other["project"]["id"],
            "chat_id": ochat["chat"]["id"],
            "message": "Apa warna peluncuran Zebra menurut keputusan?"})
        self.assertNotIn("KEPUTUSAN-99", ans2["answer"])
        _, umum = self._json("/api/chat", {
            "message": "Apa warna peluncuran Zebra menurut keputusan?"})
        self.assertNotIn("KEPUTUSAN-99", umum["answer"])
        # Ubah instruksi -> versi naik, chat B memakai yang baru.
        self._json("/api/projects/update", {
            "id": pid, "name": "Zebra",
            "instructions": "Instruksi BARU-77 berlaku."})
        _, ans3 = self._json("/api/projects/chat", {
            "project_id": pid, "chat_id": chat_b["chat"]["id"],
            "message": "Apa kode rahasia proyek Zebra?"})
        self.assertIn("BARU-77", ans3["answer"])
        self.assertGreater(ans3["context_version"], v1)
        # Pencarian lintas chat + ringkasan.
        _, found = self._json(
            "/api/projects/search?project_id=%s&q=ungu+metalik" % pid)
        self.assertTrue(any("KEPUTUSAN-99" in h["snippet"]
                            for h in found["chats"]))
        _, summary = self._json("/api/projects/summary?id=" + pid)
        self.assertIn("ringkasan lokal", summary["label"])
        self.assertTrue(any("KEPUTUSAN-99" in d["text"]
                            for d in summary["decisions"]))

    def test_ui_proyek(self):
        html = (ROOT / "webapp/static/index.html").read_text()
        js = (ROOT / "webapp/static/app.js").read_text()
        self.assertIn('data-tab="proyek"', html)
        self.assertIn("Chat Project", html)
        self.assertIn("/api/projects", js)
        raw = b"".join((ROOT / "webapp/static" / f).read_bytes()
                       for f in ("index.html", "app.js", "app.css"))
        # Spesifikasi: statis <150 KB TERKOMPRESI (aktual gzip ~39KB);
        # mentah dijaga <165 KB sejak UI model besar tanpa API.
        self.assertLess(len(gzip.compress(raw, 6)), 150_000)
        self.assertLess(len(raw), 165_000)


if __name__ == "__main__":
    unittest.main()
