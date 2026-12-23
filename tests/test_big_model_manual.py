# Model besar TANPA API (manual ChatGPT/Claude/Gemini), 23 Des 2026.
# Bukti API nyata + statis UI; login/kirim di situs penyedia adalah
# langkah manual pengguna dan TIDAK diuji/diklaim di sini.
import base64
import hashlib
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zlib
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


def make_pdf_fixture_tes(pages):
    """FIXTURE TES: PDF minimal sah, satu stream konten per halaman."""
    streams, content_ids, next_id = [], [], 3
    for text in pages:
        esc = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        data = zlib.compress(
            ("BT /F1 12 Tf 72 720 Td (%s) Tj ET" % esc).encode())
        streams.append(b"<< /Length %d /Filter /FlateDecode >>\nstream\n"
                       % len(data) + data + b"\nendstream")
        content_ids.append(next_id)
        next_id += 1
    page_ids = list(range(next_id, next_id + len(pages)))
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               ("<< /Type /Pages /Kids [%s] /Count %d >>"
                % (" ".join("%d 0 R" % i for i in page_ids),
                   len(pages))).encode()]
    objects.extend(streams)
    for cid in content_ids:
        objects.append(("<< /Type /Page /Parent 2 0 R /Contents %d 0 R "
                        "/Resources << /Font << /F1 << /Type /Font "
                        "/Subtype /Type1 /BaseFont /Helvetica >> >> >> >>"
                        % cid).encode())
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += (b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
            % (len(objects) + 1, xref))
    return bytes(out)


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
        _, paket = self._json("/api/big-model/manual/packet",
                              {"provider": "chatgpt",
                               "task": "kritik strategi kompleks"})
        status, r = self._json(
            "/api/big-model/manual/import",
            {"provider": "chatgpt", "model": "model-contoh-1",
             "answer": "Hasil analisis. password=RahasiaPalsu123 jangan bocor."})
        self.assertEqual(status, 200, r)
        self.assertEqual(r["provider"]["status"], "impor_manual_terbukti")
        # Impor terbukti BUKAN sitasi terverifikasi: tanpa sitasi sumber
        # + tanpa konteks proyek = tidak_terverifikasi/tanpa_sitasi.
        self.assertEqual(r["citation_validation"]["status"],
                         "tidak_terverifikasi")
        self.assertEqual(r["citation_validation"]["reason"], "tanpa_sitasi")
        self.assertEqual(r["import"]["task_id"], paket["task_id"])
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
                "citation": r["citation"], "project_id": None,
                "task_id": paket["task_id"],
                "citation_validation_status": "tidak_terverifikasi",
                "citation_validation_reason": "tanpa_sitasi",
                "citations_verified": 0, "citations_total": 0}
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

    def _fixture_proyek_sitasi_tes(self):
        """FIXTURE TES berlabel: proyek A PDF 2 hlm, proyek B PDF 1 hlm."""
        _, a = self._json("/api/projects",
                          {"name": "Proyek Fixture Tes A",
                           "instructions": "Jawab hanya dari sumber A."})
        pid_a = a["project"]["id"]
        _, up_a = self._json("/api/projects/sources", {
            "project_id": pid_a, "filename": "fixture-tes-a.pdf",
            "content_b64": base64.b64encode(make_pdf_fixture_tes([
                "Halaman satu fixture tes.",
                "Fakta fixture tes halaman dua."])).decode()})
        _, b = self._json("/api/projects", {"name": "Proyek Fixture Tes B"})
        pid_b = b["project"]["id"]
        _, up_b = self._json("/api/projects/sources", {
            "project_id": pid_b, "filename": "fixture-tes-b.pdf",
            "content_b64": base64.b64encode(make_pdf_fixture_tes([
                "Fakta fixture tes proyek B."])).decode()})
        return pid_a, up_a["source"]["id"], pid_b, up_b["source"]["id"]

    def _paket_lalu_impor_tes(self, pid_a, answer):
        status, paket = self._json("/api/big-model/manual/packet", {
            "provider": "chatgpt", "task": "evaluasi fixture tes",
            "project_id": pid_a})
        self.assertEqual(status, 200, paket)
        status, r = self._json("/api/big-model/manual/import", {
            "provider": "chatgpt", "model": "model-fixture-tes",
            "answer": answer, "project_id": pid_a,
            "task_id": paket["task_id"]})
        self.assertEqual(status, 200, r)
        return paket, r

    def test_paket_konteks_proyek_task_context_sumber_halaman(self):
        pid_a, src_a, _, _ = self._fixture_proyek_sitasi_tes()
        _, detail = self._json("/api/projects/detail?id=" + pid_a)
        status, paket = self._json("/api/big-model/manual/packet", {
            "provider": "claude", "task": "evaluasi fixture tes",
            "project_id": pid_a})
        self.assertEqual(status, 200, paket)
        self.assertTrue(paket["task_id"].startswith("task-"))
        self.assertEqual(paket["project_id"], pid_a)
        self.assertEqual(paket["context_version"],
                         detail["project"]["context_version"])
        ctx = paket["konteks_paket"]
        self.assertEqual(ctx["task_id"], paket["task_id"])
        self.assertEqual(ctx["sources"], [{
            "source_id": src_a, "name": "fixture-tes-a.pdf",
            "kind": "pdf", "status": "terindeks lokal",
            "page_count": 2, "pages_available": [1, 2]}])
        for marker in (paket["task_id"], pid_a, src_a,
                       "[src-..., halaman N]", "pages_available"):
            self.assertIn(marker, paket["packet_text"])
        self.assertEqual(paket["packet"]["konteks_paket"], ctx)
        self.assertEqual(paket["provider"]["pending_context"], {
            "task_id": paket["task_id"], "project_id": pid_a,
            "context_version": paket["context_version"]})
        # Tanpa project_id: tetap task_id, konteks kosong jujur.
        status, polos = self._json("/api/big-model/manual/packet", {
            "provider": "gemini", "task": "evaluasi tanpa proyek"})
        self.assertEqual(status, 200, polos)
        self.assertIsNone(polos["project_id"])
        self.assertIsNone(polos["context_version"])
        self.assertEqual(polos["konteks_paket"]["sources"], [])
        self.assertIn("tidak terverifikasi",
                      polos["konteks_paket"]["citation_note"])
        # Proyek asing ditolak, bukan diam-diam tanpa konteks.
        status, err = self._json("/api/big-model/manual/packet", {
            "provider": "gemini", "task": "x",
            "project_id": "prj-tidakada123"})
        self.assertEqual(status, 400, err)

    def test_validasi_sitasi_impor_5_kasus_fixture_tes(self):
        pid_a, src_a, _, src_b = self._fixture_proyek_sitasi_tes()
        kasus = [
            # (jawaban fixture tes, status, alasan)
            ("Fakta terbukti [%s, halaman 2]." % src_a,
             "terverifikasi", None),
            ("Fakta halaman karangan [%s, halaman 99]." % src_a,
             "tidak_terverifikasi", "halaman_salah"),
            ("Fakta ID karangan [src-tidakada123, halaman 1].",
             "tidak_terverifikasi", "id_tidak_ada"),
            ("Fakta proyek sebelah [%s, halaman 1]." % src_b,
             "tidak_terverifikasi", "proyek_lain"),
            ("Jawaban fixture tes tanpa sitasi sumber sama sekali.",
             "tidak_terverifikasi", "tanpa_sitasi"),
        ]
        for answer, status_want, reason_want in kasus:
            with self.subTest(alasan=reason_want or "cocok"):
                _, r = self._paket_lalu_impor_tes(pid_a, answer)
                v = r["citation_validation"]
                self.assertEqual(v["status"], status_want, v)
                self.assertEqual(v["reason"], reason_want, v)
                self.assertEqual(v["project_id"], pid_a)
                if status_want == "terverifikasi":
                    self.assertEqual((v["verified_count"], v["total"]),
                                     (1, 1))
                    self.assertEqual(v["label"], "sitasi terverifikasi")
                    self.assertEqual(v["citations"][0]["source_id"], src_a)
                    self.assertEqual(v["citations"][0]["page"], 2)
                else:
                    # Tidak pernah dilabeli terverifikasi.
                    self.assertNotEqual(v["label"], "sitasi terverifikasi")
                    self.assertIn("tidak terverifikasi", v["label"])
                    self.assertEqual(v["verified_count"], 0)
                # Ringkasan status API + state sama jujurnya.
                summary = r["provider"]["last_import"]["citation_validation"]
                self.assertEqual(summary["status"], status_want)
                self.assertEqual(summary["reason"], reason_want)
                state = json.loads(self.state_file.read_text(
                    encoding="utf-8"))
                saved = state["big_model_manual"]["chatgpt"]["last_import"]
                self.assertEqual(
                    saved["citation_validation"]["status"], status_want)
                self.assertEqual(saved["project_id"], pid_a)
        # Campuran benar+salah: keseluruhan TIDAK terverifikasi.
        _, r = self._paket_lalu_impor_tes(
            pid_a, "Benar [%s, halaman 1] salah [%s, halaman 99]."
            % (src_a, src_a))
        v = r["citation_validation"]
        self.assertEqual(v["status"], "tidak_terverifikasi")
        self.assertEqual((v["verified_count"], v["total"]), (1, 2))
        self.assertEqual(v["citations"][0]["status"], "terverifikasi")
        self.assertEqual(v["citations"][1]["reason"], "halaman_salah")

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
                      "Impor jawaban", 'id="big-project-select"',
                      "Tanpa konteks proyek — sitasi tidak dapat "
                      "diverifikasi",
                      "terverifikasi hanya bila ID sumber + halaman "
                      "cocok, selain itu tidak terverifikasi + alasan"):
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
                       "syncBigManualButtons", "citationValidationText",
                       "project_id: bigProjectId()",
                       "task_id: bigLastTaskId",
                       "Validasi sitasi sumber: "):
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
