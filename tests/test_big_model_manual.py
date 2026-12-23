# Model besar TANPA API (manual ChatGPT/Claude/Gemini), 23 Des 2026.
# Bukti API nyata + statis UI; login/kirim di situs penyedia adalah
# langkah manual pengguna dan TIDAK diuji/diklaim di sini.
import hashlib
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

from rusa_ai.audit import AuditLog  # noqa: E402
from webapp.server import make_server  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "webapp" / "static" / "index.html").read_text(encoding="utf-8")
JS = (ROOT / "webapp" / "static" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "webapp" / "static" / "app.css").read_text(encoding="utf-8")

URL_RESMI = {"chatgpt": "https://chatgpt.com/",
             "claude": "https://claude.ai/",
             "gemini": "https://gemini.google.com/"}


class BigModelManualTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.state_file = Path(cls.tmp.name) / "state.json"
        cls._old_state = os.environ.get("WEBAPP_STATE_FILE")
        os.environ["WEBAPP_STATE_FILE"] = str(cls.state_file)
        for var in ("RUSAAI_VERITY_MCP_URL", "RUSAAI_STUDIO_MCP_URL",
                    "RUSA_BIG_MODEL_URL", "RUSA_BIG_MODEL",
                    "RUSA_BIG_MODEL_API_KEY"):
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
        if cls._old_state is None:
            os.environ.pop("WEBAPP_STATE_FILE", None)
        else:
            os.environ["WEBAPP_STATE_FILE"] = cls._old_state
        cls.tmp.cleanup()

    def setUp(self):
        # State segar tiap tes: fixture tidak pernah mengklaim terhubung.
        self.state_file.write_text("{}", encoding="utf-8")
        audit = self.state_file.parent / "audit.jsonl"
        if audit.exists():
            audit.unlink()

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

    def _providers(self):
        status, r = self._json("/api/big-model/manual")
        self.assertEqual(status, 200)
        return {p["id"]: p for p in r["providers"]}

    def test_status_awal_siap_login_manual_url_resmi_tanpa_klaim(self):
        providers = self._providers()
        self.assertEqual(set(providers), set(URL_RESMI))
        for pid, p in providers.items():
            self.assertEqual(p["url"], URL_RESMI[pid])
            self.assertEqual(p["status"], "siap_login_manual")
            self.assertEqual(p["status_label"], "siap login manual")
            self.assertIsNone(p["last_import"])
            self.assertEqual(p["imports_count"], 0)
        # Jalur env/API tetap jujur terpisah dari jalur manual.
        status, r = self._json("/api/big-model")
        self.assertEqual(status, 200)
        self.assertEqual(r["big_model"]["status"], "BLOCKED_NEEDS_BIG_MODEL")
        self.assertEqual(r["big_model_manual"]["mode"], "manual_tanpa_api")

    def test_paket_teredaksi_rahasia_tidak_lolos_status_menunggu(self):
        rahasia = ["RahasiaPalsu123", "sk-palsu-1234567890abcdef",
                   "tokenbearerpalsu123456", "orang.contoh@example.com",
                   "A" * 40, "654321", "sesi-palsu-123456"]
        task = ("evaluasi arsitektur; password=RahasiaPalsu123 "
                "api_key=sk-palsu-1234567890abcdef "
                "Authorization: Bearer tokenbearerpalsu123456 "
                "email orang.contoh@example.com token " + "A" * 40 +
                " otp=654321 cookie=sesi-palsu-123456")
        status, r = self._json("/api/big-model/manual/packet",
                               {"provider": "claude", "task": task,
                                "reasoning_level": "lebih_besar"})
        self.assertEqual(status, 200, r)
        for s in rahasia:
            self.assertNotIn(s, r["packet_text"])
        self.assertIn("[REDACTED]", r["packet_text"])
        self.assertEqual(r["provider"]["status"], "menunggu_jawaban")
        self.assertEqual(r["provider"]["status_label"], "menunggu jawaban")
        providers = self._providers()
        self.assertEqual(providers["claude"]["status"], "menunggu_jawaban")
        self.assertEqual(providers["chatgpt"]["status"], "siap_login_manual")
        self.assertEqual(providers["gemini"]["status"], "siap_login_manual")

    def test_impor_bersitasi_state_audit_status_impor_manual_terbukti(self):
        self._json("/api/big-model/manual/packet",
                   {"provider": "chatgpt", "task": "kritik strategi kompleks"})
        status, r = self._json(
            "/api/big-model/manual/import",
            {"provider": "chatgpt", "model": "model-contoh-1",
             "answer": "Hasil analisis. password=RahasiaPalsu123 jangan bocor."})
        self.assertEqual(status, 200, r)
        self.assertEqual(r["provider"]["status"], "impor_manual_terbukti")
        self.assertEqual(r["provider"]["status_label"], "impor manual terbukti")
        self.assertIn("ChatGPT", r["citation"])
        self.assertIn("model-contoh-1", r["citation"])
        self.assertIn(r["import"]["imported_at"], r["citation"])
        self.assertNotIn("RahasiaPalsu123", r["import"]["answer"])
        # State lokal menyimpan sitasi + jawaban teredaksi.
        state = json.loads(self.state_file.read_text(encoding="utf-8"))
        saved = state["big_model_manual"]["chatgpt"]["last_import"]
        self.assertEqual(saved["citation"], r["citation"])
        self.assertEqual(saved["model"], "model-contoh-1")
        self.assertNotIn("RahasiaPalsu123", json.dumps(state))
        # Audit: entri impor berpenyedia + digest sitasi yang bisa dicek.
        audit_path = self.state_file.parent / "audit.jsonl"
        entries = [json.loads(x) for x in
                   audit_path.read_text(encoding="utf-8").splitlines() if x]
        impor = [e for e in entries
                 if e["event"] == "big_model_manual_import"]
        self.assertEqual(len(impor), 1)
        self.assertEqual(impor[0]["tool"], "chatgpt")
        args = {"provider": "chatgpt", "model": "model-contoh-1",
                "imported_at": r["import"]["imported_at"],
                "citation": r["citation"]}
        canon = json.dumps(args, sort_keys=True, ensure_ascii=False,
                           separators=(",", ":"), default=str)
        self.assertEqual(impor[0]["args_digest"],
                         hashlib.sha256(canon.encode()).hexdigest())
        self.assertTrue(AuditLog(str(audit_path)).verify_chain()["ok"])
        # Penyedia lain tidak ikut terhubung.
        providers = self._providers()
        self.assertEqual(providers["claude"]["status"], "siap_login_manual")
        self.assertEqual(providers["gemini"]["status"], "siap_login_manual")

    def test_impor_json_finishing_dan_transisi_paket_baru(self):
        jawaban = json.dumps({"answer": "Jawaban finishing",
                              "reasoning_summary": "ringkas",
                              "risks": ["risiko"], "next_steps": ["langkah"]})
        status, r = self._json("/api/big-model/manual/import",
                               {"provider": "gemini", "model": "gemini-contoh",
                                "answer": jawaban})
        self.assertEqual(status, 200, r)
        self.assertEqual(r["import"]["format"], "json_finishing")
        self.assertEqual(r["import"]["answer"], "Jawaban finishing")
        self.assertEqual(r["provider"]["status"], "impor_manual_terbukti")
        # Paket baru sesudah impor: kembali menunggu, sitasi lama tetap ada.
        status, r = self._json("/api/big-model/manual/packet",
                               {"provider": "gemini", "task": "evaluasi lagi"})
        self.assertEqual(status, 200, r)
        self.assertEqual(r["provider"]["status"], "menunggu_jawaban")
        self.assertIsNotNone(r["provider"]["last_import"])
        status, r = self._json("/api/big-model/manual/import",
                               {"provider": "gemini", "model": "gemini-contoh",
                                "answer": "Jawaban kedua"})
        self.assertEqual(status, 200, r)
        self.assertEqual(r["provider"]["status"], "impor_manual_terbukti")
        self.assertEqual(r["provider"]["imports_count"], 2)

    def test_validasi_input_ditolak(self):
        for path, body in [
                ("/api/big-model/manual/packet",
                 {"provider": "penyedia-asing", "task": "x"}),
                ("/api/big-model/manual/packet",
                 {"provider": "chatgpt", "task": "  "}),
                ("/api/big-model/manual/packet",
                 {"provider": "chatgpt", "task": "x",
                  "reasoning_level": "super"}),
                ("/api/big-model/manual/import",
                 {"provider": "chatgpt", "model": "", "answer": "x"}),
                ("/api/big-model/manual/import",
                 {"provider": "chatgpt", "model": "m", "answer": " "}),
                ("/api/big-model/manual/import",
                 {"provider": "asing", "model": "m", "answer": "x"})]:
            status, r = self._json(path, body)
            self.assertEqual(status, 400, (path, body, r))
            self.assertFalse(r["ok"])

    def test_ui_pilihan_handler_status_jujur_tanpa_voice(self):
        for pid in URL_RESMI:
            self.assertIn('data-big-provider="%s"' % pid, HTML)
        for label in ("ChatGPT", "Claude", "Gemini", "siap login manual",
                      "Salin paket teredaksi", "Buka penyedia di tab baru",
                      "Impor jawaban"):
            self.assertIn(label, HTML)
        # Setiap tombol manual punya handler nyata di JS.
        for bid in ("btn-big-copy", "btn-big-open", "btn-big-import-toggle",
                    "btn-big-import"):
            self.assertIn('$("%s").addEventListener' % bid, JS, bid)
        for marker in ('querySelectorAll("[data-big-provider]")',
                       'api("/api/big-model/manual")',
                       'post("/api/big-model/manual/packet"',
                       'post("/api/big-model/manual/import"',
                       "navigator.clipboard.writeText(r.packet_text)",
                       'window.open(sel.url, "_blank", "noopener,noreferrer")',
                       "impor_manual_terbukti", "menunggu_jawaban",
                       "syncBigManualButtons"):
            self.assertIn(marker, JS)
        # Disabled selalu beralasan (title) di HTML awal + disinkronkan JS.
        self.assertIn('id="btn-big-copy" disabled title=', HTML)
        self.assertIn('id="btn-big-open" disabled title=', HTML)
        self.assertIn('id="btn-big-import" disabled title=', HTML)
        # URL resmi hanya dari backend; statis tanpa URL eksternal/voice.
        self.assertNotIn("https://", HTML + JS + CSS)
        self.assertNotIn("btn-voice", HTML + JS)
        self.assertNotIn("btn-mic", HTML + JS)
        # Rapi: satu kolom, jarak seragam, sejajar kiri.
        self.assertIn(".big-manual{display:grid;gap:var(--s2)", CSS)
        self.assertIn("text-align:left", CSS)


if __name__ == "__main__":
    unittest.main()
