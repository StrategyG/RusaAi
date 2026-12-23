# Tes celah deploy 23 Des 2026: PDF terindeks+sitasi+isolasi, jadwal
# target agent proyek langsung, panel kanan, backup/restore, pindai
# rahasia, workflow CI, skrip uji PC/HP.
import base64
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zlib
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["WEBAPP_SCHEDULER"] = "0"
from webapp import schedules as sched  # noqa: E402
from webapp.projects import extract_pdf_pages  # noqa: E402
from webapp.server import make_server  # noqa: E402
sys.path.insert(0, str(ROOT / "scripts"))
import backup_state  # noqa: E402
import cek_rahasia  # noqa: E402


def make_pdf(pages, compress=True):
    """PDF minimal sah: satu stream konten per halaman."""
    objects, offsets = [], []
    content_ids = []
    next_id = 3
    streams = []
    for text in pages:
        esc = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = ("BT /F1 12 Tf 72 720 Td (%s) Tj ET" % esc).encode()
        if compress:
            data = zlib.compress(stream)
            header = b"<< /Length %d /Filter /FlateDecode >>" % len(data)
        else:
            data = stream
            header = b"<< /Length %d >>" % len(data)
        streams.append(header + b"\nstream\n" + data + b"\nendstream")
        content_ids.append(next_id)
        next_id += 1
    page_ids = list(range(next_id, next_id + len(pages)))
    kids = " ".join("%d 0 R" % i for i in page_ids)
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(("<< /Type /Pages /Kids [%s] /Count %d >>"
                    % (kids, len(pages))).encode())
    objects.extend(streams)
    for cid in content_ids:
        objects.append(("<< /Type /Page /Parent 2 0 R /Contents %d 0 R "
                        "/Resources << /Font << /F1 << /Type /Font "
                        "/Subtype /Type1 /BaseFont /Helvetica >> >> >> >>"
                        % cid).encode())
    out = bytearray(b"%PDF-1.4\n")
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


class DeployGateTest(unittest.TestCase):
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

    def _project_agent_pdf(self):
        _, made = self._json("/api/projects", {"name": "PdfProj"})
        pid = made["project"]["id"]
        pdf = make_pdf([
            "Halaman pembuka tanpa fakta unik.",
            "Kode gudang PDF adalah PDF-UNIK-5521 untuk rak timur."])
        _, up = self._json("/api/projects/sources", {
            "project_id": pid, "filename": "panduan.pdf",
            "content_b64": base64.b64encode(pdf).decode()})
        _, chat = self._json("/api/projects/chats", {"project_id": pid})
        _, agent = self._json("/api/projects/agents", {
            "project_id": pid, "name": "Agent PDF", "role": "riset",
            "charter": "Jawab dari sumber PDF, sebut halaman.",
            "source_ids": [up["source"]["id"]]})
        return pid, chat["chat"]["id"], up, agent["agent"]["id"]

    def test_pdf_terindeks_sitasi_halaman_isolasi(self):
        pid, cid, up, aid = self._project_agent_pdf()
        self.assertEqual(up["source"]["status"], "terindeks lokal")
        self.assertEqual(up["source"]["page_count"], 2)
        _, ans = self._json("/api/projects/chat", {
            "project_id": pid, "chat_id": cid,
            "message": "Apa kode gudang PDF untuk rak timur?"})
        self.assertIn("PDF-UNIK-5521", ans["answer"])
        self.assertIn("panduan.pdf, halaman 2", ans["answer"])
        self.assertEqual(ans["hits"][0]["page"], 2)
        # Isolasi: proyek lain + chat umum tidak tahu isi PDF.
        _, other = self._json("/api/projects", {"name": "LainPdf"})
        _, ochat = self._json("/api/projects/chats",
                              {"project_id": other["project"]["id"]})
        _, ans2 = self._json("/api/projects/chat", {
            "project_id": other["project"]["id"],
            "chat_id": ochat["chat"]["id"],
            "message": "Apa kode gudang PDF untuk rak timur?"})
        self.assertNotIn("PDF-UNIK-5521", ans2["answer"])
        _, umum = self._json("/api/chat", {
            "message": "Apa kode gudang PDF untuk rak timur?"})
        self.assertNotIn("PDF-UNIK-5521", umum["answer"])

    def test_pdf_tanpa_teks_dan_bukan_pdf_jujur(self):
        self.assertEqual(extract_pdf_pages(make_pdf(["Halo dunia"])),
                         ["Halo dunia"])
        self.assertEqual(extract_pdf_pages(
            make_pdf(["Tanpa kompresi"], compress=False)), ["Tanpa kompresi"])
        with self.assertRaises(ValueError):
            extract_pdf_pages(b"bukan pdf sama sekali")
        _, made = self._json("/api/projects", {"name": "ScanProj"})
        pid = made["project"]["id"]
        scan = b"%PDF-1.4\n1 0 obj << /Type /XObject /Subtype /Image >> endobj\n%%EOF"
        _, up = self._json("/api/projects/sources", {
            "project_id": pid, "filename": "pindai.pdf",
            "content_b64": base64.b64encode(scan).decode()})
        self.assertEqual(up["source"]["status"],
                         "tersimpan, belum terindeks teks")
        self.assertIn("tidak dikarang", up["source"]["note"])
        code, err = self._json("/api/projects/sources", {
            "project_id": pid, "filename": "palsu.pdf",
            "content_b64": base64.b64encode(b"MZ bukan pdf").decode()})
        self.assertEqual(code, 400)

    def test_jadwal_agent_proyek_langsung_idempoten_gerbang(self):
        pid, cid, up, aid = self._project_agent_pdf()
        slot = int(datetime(2026, 12, 28, 7, 0,
                            tzinfo=sched.JAKARTA).timestamp())
        created = sched.create_schedule({
            "name": "Agent pagi", "task": "Apa kode gudang PDF rak timur?",
            "target_type": "agent_proyek", "project_id": pid,
            "agent_id": aid, "start_at": slot, "pattern": "harian",
            "reasoning_level": "lokal", "enabled": True}, now=slot - 3600)
        sid = created["schedule"]["id"]
        self.assertIn("Agent proyek Agent PDF", created["schedule"]["target_label"])
        self.assertIn("WIB", created["schedule"]["next_run_jakarta"])
        calls = []
        factory = lambda level: (lambda text: calls.append(text) or
                                 {"answer": "x", "meta": {}})
        results = sched.tick_schedules(factory, now=slot + 30)
        mine = [r for r in results if r.get("run", {}).get("schedule_id") == sid]
        self.assertEqual(len(mine), 1)
        self.assertEqual(mine[0]["run"]["status"], "PASS")
        ev = mine[0]["run"]["evidence"]
        self.assertEqual(ev["target_type"], "agent_proyek")
        # Sitasi bukti membawa nama+halaman DAN source_id kanonis
        # [src-..., halaman N] agar bisa divalidasi mesin.
        self.assertTrue(any(
            s.startswith("panduan.pdf, halaman 2 [src-")
            and s.endswith(", halaman 2]") for s in ev["sources"]),
            ev["sources"])
        self.assertEqual(calls, [])  # langsung ke agent, bukan chat/processor
        # Tick ulang slot sama: tidak menggandakan eksekusi/pesan agent.
        sched.tick_schedules(factory, now=slot + 40)
        runs = [r for r in sched.schedules_payload()["runs"]
                if r["schedule_id"] == sid]
        self.assertEqual(len(runs), 1)
        _, agents = self._json("/api/projects/agents?project_id=" + pid)
        msgs = [m for m in agents["agents"][0]["messages"]
                if "kode gudang PDF" in m["text"]]
        self.assertEqual(len(msgs), 2)  # tugas + jawaban, sekali saja
        # Gerbang biaya/publish tetap BLOCKED untuk target agent.
        gated = sched.create_schedule({
            "name": "Agent publish", "task": "publish video dan bayar iklan",
            "target_type": "agent_proyek", "project_id": pid,
            "agent_id": aid, "start_at": slot, "pattern": "sekali",
            "enabled": True}, now=slot - 3600)
        results = sched.tick_schedules(factory, now=slot + 50)
        mine = [r for r in results
                if r.get("run", {}).get("schedule_id") == gated["schedule"]["id"]]
        self.assertEqual(mine[0]["run"]["status"], "BLOCKED")
        self.assertIn("persetujuan", mine[0]["run"]["reason"])
        # Agent dari proyek lain ditolak (isolasi).
        with self.assertRaises(ValueError):
            sched.create_schedule({
                "name": "Salah proyek", "task": "cek",
                "target_type": "agent_proyek", "project_id": "prj-xxxx",
                "agent_id": aid, "start_at": slot, "pattern": "sekali"},
                now=slot - 3600)

    def test_panel_kanan_dan_form_jadwal_agent_ui(self):
        html = (ROOT / "webapp/static/index.html").read_text()
        js = (ROOT / "webapp/static/app.js").read_text()
        css = (ROOT / "webapp/static/app.css").read_text()
        for marker in ('id="right-panel"', 'id="btn-right-panel"',
                       'aria-controls="right-panel"', 'id="rp-tasks"',
                       'id="rp-sources"', 'id="rp-status"',
                       "agent proyek langsung"):
            self.assertIn(marker, html)
        for marker in ("loadRightPanel", "rusaai-right-panel",
                       "agent_proyek", "Agent proyek: "):
            self.assertIn(marker, js)
        self.assertIn(".chat-layout.panel-open", css)
        self.assertIn(".right-panel[hidden]", css)

    def test_backup_restore_drill_dan_tolak_rusak(self):
        with tempfile.TemporaryDirectory() as td:
            state = Path(td) / "state.json"
            state.write_text(json.dumps({"projects": [{"id": "p1"}]}))
            out = Path(td) / "backup.json"
            digest = backup_state.backup(state, out)
            self.assertTrue(Path(str(out) + ".sha256").is_file())
            restored = Path(td) / "restored.json"
            backup_state.restore(out, restored)
            self.assertEqual(json.loads(restored.read_text()),
                             {"projects": [{"id": "p1"}]})
            self.assertEqual(backup_state.sha256(out), digest)
            # Menimpa tanpa --force ditolak; backup rusak ditolak hash.
            with self.assertRaises(SystemExit):
                backup_state.restore(out, restored)
            out.write_text('{"projects": []}')
            with self.assertRaises(SystemExit):
                backup_state.restore(out, Path(td) / "x.json")

    def test_pindai_rahasia_dan_workflow_ci(self):
        self.assertEqual(cek_rahasia.scan(ROOT), [])
        # Salinan terverifikasi di docs/; pemasangan ke
        # .github/workflows/ci.yml butuh scope workflow (gerbang CI
        # BLOCKED sampai terpasang + hijau, lihat DEPLOY-GATE).
        wf = ROOT / ".github/workflows/ci.yml"
        if not wf.is_file():
            wf = ROOT / "docs/ci-workflow.yml"
        self.assertTrue(wf.is_file())
        text = wf.read_text()
        for marker in ("pull_request", "unittest discover -s tests",
                       "cek_rahasia.py", "/api/health", "permissions:",
                       "contents: read"):
            self.assertIn(marker, text)
        self.assertNotIn("secrets.", text)

    def test_skrip_uji_pc_hp_dan_dokumen_gerbang(self):
        for rel in ("scripts/uji_pc_hp.py", "scripts/backup_state.py",
                    "docs/DEPLOY-GATE.md", "docs/UJI-PC-HP.md",
                    "SECURITY.md", "CONTRIBUTING.md"):
            self.assertTrue((ROOT / rel).is_file(), rel)
        gate = (ROOT / "docs/DEPLOY-GATE.md").read_text()
        for marker in ("BLOCKED", "NOT VERIFIED", "rollback",
                       "backup", "health", "lisensi"):
            self.assertIn(marker, gate.casefold() if marker.islower() else gate)


if __name__ == "__main__":
    unittest.main()
