# Audit tombol/fitur v1.4.0: tidak ada tombol mati/palsu.
# Bukti statis (HTML/JS) + API nyata; perilaku browser nyata
# (klik, kamera, clipboard, share) NOT VERIFIED di VM ini.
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

from webapp.server import make_server  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "webapp" / "static" / "index.html").read_text(encoding="utf-8")
JS = (ROOT / "webapp" / "static" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "webapp" / "static" / "app.css").read_text(encoding="utf-8")


class ButtonsAuditTest(unittest.TestCase):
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

    def test_semua_tombol_id_punya_handler_atau_nonaktif_beralasan(self):
        ids = re.findall(r'<button[^>]*\bid="([^"]+)"', HTML)
        self.assertGreater(len(ids), 15)
        for bid in ids:
            if bid == "btn-schedule-save":
                # Tombol submit formulir jadwal: handler di form-nya.
                self.assertIn('$("schedule-form").addEventListener("submit"', JS)
                continue
            self.assertIn('$("%s").addEventListener' % bid, JS,
                          "tombol tanpa handler: " + bid)
        # Proyek kini nyata (Chat Project v1.7.0): kartu aktif ke tab proyek.
        self.assertIn('data-go="proyek"', HTML)
        self.assertIn('data-tab="proyek"', HTML)
        # Tombol ikon punya aria-label.
        for tag in re.findall(r'<button[^>]*class="[^"]*icon-btn[^"]*"[^>]*>',
                              HTML):
            self.assertIn("aria-label=", tag)
        self.assertNotIn("btn-voice", HTML + JS)
        self.assertNotIn("btn-mic", HTML + JS)
        self.assertNotIn("SpeechRecognition", JS)

    def test_sidebar_esc_klik_luar_pengaturan_pil(self):
        for marker in ('e.key !== "Escape"', "closeSidebarMobile()",
                       '$("sidebar-scrim").addEventListener',
                       '$("btn-settings").addEventListener',
                       '$("btn-clear-history").addEventListener',
                       '$("btn-clear-feedback").addEventListener',
                       '$("btn-orchestrator").addEventListener',
                       'id="settings-panel"', 'id="btn-orchestrator"'):
            self.assertIn(marker, HTML + JS)

    def test_composer_enter_stop_autoresize_kirim_nonaktif(self):
        self.assertIn('id="btn-send" type="button" class="primary send" '
                      'aria-label="Kirim pesan" disabled', HTML)
        for marker in ("AbortController", "chatAbort.abort()",
                       "Dibatalkan pengguna",
                       "mungkin tetap selesai di server",
                       'id="processing-note"', 'id="btn-stop"',
                       "function syncComposer()",
                       "ta.scrollHeight",
                       '$("btn-send").disabled = !ta.value.trim()',
                       'e.key === "Enter" && !e.shiftKey'):
            self.assertIn(marker, HTML + JS)

    def test_lampiran_pratinjau_hapus_batas(self):
        for marker in ('id="attach-preview"', 'id="btn-attach-remove"',
                       'id="attach-error"', "URL.createObjectURL",
                       "URL.revokeObjectURL", "ATTACH_MAX",
                       "10 * 1024 * 1024", "5 * 1024 * 1024",
                       "Lampiran ditolak: Kamera/Foto hanya menerima gambar",
                       "melebihi batas", "belum dianalisis model"):
            self.assertIn(marker, HTML + JS)

    def test_aksi_jawaban_dan_pencarian_riwayat(self):
        for marker in ("navigator.clipboard.writeText", "rusaai-feedback:",
                       "navigator.share", "jawaban-rusaai.txt",
                       "answer-menu", "Unduh jawaban (.txt)",
                       'id="history-search"',
                       "Tidak ada percakapan yang cocok"):
            self.assertIn(marker, HTML + JS)

    def test_ganti_nama_worker_api(self):
        _, r = self._json("/api/workers")
        worker = next(w for w in r["workers"] if w["name"] == "Marketing")
        status, r = self._json("/api/workers/rename",
                               {"id": worker["id"], "name": "Distribusi"})
        self.assertEqual(status, 200)
        self.assertEqual(r["worker"]["name"], "Distribusi")
        status, _ = self._json("/api/workers/rename",
                               {"id": worker["id"], "name": "Produksi"})
        self.assertEqual(status, 400)  # duplikat aktif ditolak
        status, r = self._json("/api/workers/rename",
                               {"id": worker["id"], "name": "Marketing"})
        self.assertEqual(status, 200)
        self.assertIn("Ganti nama", JS)
        self.assertIn("/api/workers/rename", JS)

    def test_target_sentuh_dan_reduced_motion(self):
        self.assertIn("prefers-reduced-motion", CSS)
        self.assertIn("min-height:44px", CSS)
        self.assertIn(":focus-visible", CSS)
        self.assertNotIn("backdrop-filter", CSS)


if __name__ == "__main__":
    unittest.main()
