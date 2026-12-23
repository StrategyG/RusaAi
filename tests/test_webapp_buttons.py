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
        submit_forms = {
            "btn-schedule-save": "schedule-form",
            "btn-worker-save": "worker-form",
            "btn-project-save": "project-form",
            "btn-agent-save": "agent-form",
            "btn-template-save": "template-form",
        }
        for bid in ids:
            if bid in submit_forms:
                # Tombol submit: handler nyata di form-nya.
                self.assertIn(
                    '$("%s").addEventListener("submit"' % submit_forms[bid], JS)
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


    def test_semua_tombol_statis_bertipe_dan_grup_data_berhandler(self):
        from html.parser import HTMLParser

        class Buttons(HTMLParser):
            def __init__(self):
                super().__init__()
                self.buttons = []

            def handle_starttag(self, tag, attrs):
                if tag == "button":
                    self.buttons.append(dict(attrs))

        parser = Buttons()
        parser.feed(HTML)
        self.assertGreaterEqual(len(parser.buttons), 75)
        for btn in parser.buttons:
            self.assertIn(btn.get("type"), ("button", "submit"), btn)
            if "disabled" in btn:
                # Nonaktif wajib beralasan tampil (title/alasan terkait).
                self.assertTrue(btn.get("title") or
                                btn.get("aria-describedby"), btn)
        # Setiap grup tombol data-* punya handler delegasi di app.js.
        for attr, marker in (
                ("data-tab",
                 'for (const btn of document.querySelectorAll('
                 '".tabs [data-tab]"))'),
                ("data-nav",
                 'querySelectorAll(".bottom-nav [data-nav]")) {\n'
                 '  b.addEventListener'),
                ("data-go",
                 'for (const card of document.querySelectorAll('
                 '".menu-card[data-go]"))'),
                ("data-plus",
                 'for (const item of document.querySelectorAll("[data-plus]"))'),
                ("data-reasoning-level",
                 'querySelectorAll("[data-reasoning-level]"))\n'
                 '  b.addEventListener'),
                ("data-flow-mode",
                 'querySelectorAll("[data-flow-mode]"))\n'
                 '  b.addEventListener')):
            self.assertIn(attr + "=", HTML, attr)
            self.assertIn(marker, JS, attr)
            self.assertIn("addEventListener", JS[JS.index(marker):][:300],
                          attr)

    def test_tombol_dinamis_semua_berhandler_dan_bertipe(self):
        # el() memberi type=button ke semua tombol dinamis.
        self.assertIn('if (tag === "button") n.type = "button"', JS)
        sites = re.findall(r'const (\w+) = el\("button"', JS)
        self.assertGreaterEqual(len(sites), 35)
        for var in sites:
            self.assertIn(var + ".addEventListener", JS,
                          "tombol dinamis tanpa handler: " + var)
        # Saklar plugin/skill (checkbox) juga berhandler change -> API.
        self.assertEqual(JS.count('sw.addEventListener("change"'), 2)

    def test_endpoint_js_semua_ada_di_server(self):
        server = (ROOT / "webapp" / "server.py").read_text(encoding="utf-8")
        routes = set(re.findall(r'"(/api/[^"]+)"', server))
        used = set(re.findall(r'["\'`](/api/[^"\'` ?]+)', JS))
        self.assertGreater(len(used), 30)
        self.assertEqual(used - routes, set(),
                         "endpoint JS tanpa route server")
        # Handler kunci -> endpoint nyata.
        for marker in ('post("/api/chat"', 'post("/api/route"',
                       'post("/api/policy"', 'post("/api/policy-remote"',
                       'api("/api/manifest")', 'api("/api/cost")',
                       'post("/api/eval120"', 'post("/api/flow/mode"',
                       'api("/api/flow")',
                       'post("/api/projects/agents/assign"',
                       'post("/api/orchestrator/assign"',
                       'post("/api/schedules/run-now"',
                       'post("/api/templates/import"',
                       'api("/api/templates/export")'):
            self.assertIn(marker, JS, marker)

    def test_navigasi_semua_panel_dan_hidden_menang(self):
        panels = re.findall(r'id="tab-([a-z]+)"', HTML)
        self.assertGreaterEqual(len(panels), 9)
        m = re.search(r"const PANELS = \[([^\]]+)\]", JS)
        self.assertIsNotNone(m)
        listed = re.findall(r'"([a-z]+)"', m.group(1))
        self.assertEqual(sorted(listed), sorted(set(panels)))
        self.assertIn("function showTab(name)", JS)
        self.assertIn('$("tab-" + panel).hidden = panel !== name', JS)
        # Setiap panel bisa dicapai dari tab atas.
        for panel in set(panels):
            self.assertIn('data-tab="%s"' % panel, HTML, panel)
        # [hidden] harus menang atas display:grid/flex panel (penyebab
        # panel bertumpuk), dan tab tidak boleh disembunyikan CSS.
        self.assertIn("[hidden]{display:none!important}", CSS)
        self.assertNotIn(".tabs{display:none}", CSS.replace(" ", ""))

    def test_regresi_assign_agent_dan_jadwal_agent(self):
        # loadWorkers dulu memakai `pr` tak terdefinisi (ReferenceError).
        start = JS.index("async function loadWorkers()")
        body = JS[start:JS.index("function showOrchestrator()", start)]
        self.assertIn('const pr = await api("/api/projects")', body)
        self.assertIn('"agent:" + p.id + ":" + a.id', body)
        # Target agent dari panel Tugaskan ke endpoint agent, bukan worker.
        self.assertIn('target.startsWith("agent:")', JS)
        # Jadwal menawarkan target agent proyek juga.
        start = JS.index("async function loadSchedules()")
        body = JS[start:JS.index('$("schedule-form")', start)]
        self.assertIn('"agent:" + p.id + ":" + a.id', body)
        # Alasan disabled tampil untuk Tugaskan/Kirim proyek/QC.
        self.assertIn('id="assign-reason"', HTML)
        self.assertIn("function syncAssign()", JS)
        self.assertIn("function syncProjectSend()", JS)
        self.assertIn("tidak ada worker QC terpisah", JS)

    def test_susunan_satu_kolom_skala_jarak_seragam(self):
        # Satu definisi token; tidak ada var() merujuk dirinya sendiri.
        self.assertIsNone(re.search(r"--([\w-]+):var\(--\1\)", CSS))
        for token in ("--s1:4px", "--s2:8px", "--s3:12px", "--s4:16px",
                      "--s5:20px", "--s6:24px", "--s7:32px"):
            self.assertIn(token, CSS)
        # margin/padding/gap hanya token skala, 0, auto, atau calc token.
        bad = []
        for prop, value in re.findall(
                r"(margin|padding|gap)(?:-[a-z]+)?:([^;}]+)", CSS):
            for part in value.split():
                if part in ("0", "auto") or part.startswith("var(--s") or \
                        part.startswith("var(--screen") or \
                        part.startswith("calc(var(--s") or \
                        part in ("+", "env(safe-area-inset-bottom))"):
                    continue
                bad.append((prop, value))
        self.assertEqual(bad, [])
        # Satu kolom isi + kartu sejajar kiri.
        self.assertIn(".grid{display:grid;gap:var(--s4);"
                      "grid-template-columns:1fr}", CSS)
        self.assertIn("text-align:left", CSS)
        # Kotak reasoning tetap di dalam composer, tanpa voice/mic.
        pill = HTML.index('class="composer-pill"')
        self.assertLess(pill, HTML.index('id="btn-reasoning"'))
        self.assertLess(HTML.index('id="btn-reasoning"'),
                        HTML.index('id="btn-send"'))

    def test_nonaktif_jujur_policy_remote_dan_model_besar(self):
        # Tanpa endpoint MCP VPS: probe nyata, hasil jujur bukan sukses palsu.
        status, r = self._json("/api/policy-remote",
                               {"tool": "verity_health", "args": {}})
        self.assertIn(status, (200, 409))
        if status != 200:
            self.assertFalse(r.get("ok"))
            self.assertTrue(r.get("status") or r.get("detail"))
        # Reasoning standar tanpa model besar: BLOCKED jujur, chat lokal jalan.
        status, r = self._json("/api/chat", {
            "message": "analisis arsitektur dan strategi routing kompleks",
            "mode": "otomatis", "reasoning_level": "standar"})
        self.assertEqual(status, 200)
        self.assertEqual(r["reasoning"]["status"], "BLOCKED_NEEDS_BIG_MODEL")
        self.assertIn("BLOCKED_NEEDS_BIG_MODEL", r["answer"])
        # Mode Flow: status VPS jujur, premium tidak diklaim aktif.
        status, r = self._json("/api/flow")
        self.assertEqual(status, 200)
        self.assertIn("vps_status", r)
        if not r.get("premium_active"):
            self.assertTrue(
                "NOT VERIFIED" in r["vps_status"] + r["detail"] or
                "BELUM TERHUBUNG" in r["vps_status"] + r["detail"],
                r["vps_status"])


if __name__ == "__main__":
    unittest.main()
