# Tes UI/performa webapp v1.2.1: ukuran statis, tanpa aset eksternal/emoji-ikon,
# gzip + ETag/304, struktur sidebar lipat/composer, batas render di JS.
import gzip
import json
import os
import re
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from webapp.server import make_server  # noqa: E402

STATIC = ROOT / "webapp" / "static"
EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF]")


class WebAppUiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(port=0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever,
                                      daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def _req(self, path, headers=None, body=None):
        url = "http://127.0.0.1:%d%s" % (self.port, path)
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(
            url, data=data,
            headers={"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=10) as res:
                return res.status, res.headers, res.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def test_ukuran_statis_di_bawah_160kb(self):
        # Anggaran naik 150->160KB untuk UI model besar tanpa API
        # (23 Des 2026); gzip ketiganya ~39KB, server mengirim gzip.
        sizes = {name: (STATIC / name).stat().st_size
                 for name in ("index.html", "app.css", "app.js")}
        self.assertLess(sum(sizes.values()), 160 * 1024, sizes)

    def test_tanpa_url_eksternal_dan_emoji_ikon(self):
        for name in ("index.html", "app.css", "app.js"):
            text = (STATIC / name).read_text(encoding="utf-8")
            cleaned = text.replace("http://127.0.0.1", "")
            self.assertNotIn("http://", cleaned, name)
            self.assertNotIn("https://", cleaned, name)
            self.assertNotIn("@import", text, name)
            self.assertIsNone(EMOJI_RE.search(text), name)

    def test_struktur_sidebar_composer_dan_label_jujur(self):
        status, _, raw = self._req("/")
        self.assertEqual(status, 200)
        html = raw.decode()
        for marker in ('id="btn-sidebar"', 'id="chat-sidebar"',
                       'id="sidebar-scrim"', 'class="composer"',
                       "Plugin MCP (layanan terpisah di VPS)",
                       "lokal (uji)", "NOT VERIFIED",
                       "BLOCKED_NEEDS_BIG_MODEL",
                       'aria-label="Muat ulang status"',
                       'aria-controls="chat-sidebar"'):
            self.assertIn(marker, html)
        css = (STATIC / "app.css").read_text(encoding="utf-8")
        self.assertIn("prefers-reduced-motion", css)
        self.assertIn("safe-area-inset-bottom", css)
        self.assertIn(":focus-visible", css)

    def test_batas_render_di_js(self):
        js = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("const MSG_PAGE = 30", js)
        self.assertIn("SKILL_RENDER_LIMIT = 60", js)
        self.assertIn("setTimeout(loadSkills, 180)", js)
        self.assertIn("appendMessage", js)
        self.assertIn("createDocumentFragment", js)


    def test_smooth_fluid_tanpa_animasi_layout(self):
        css = (STATIC / "app.css").read_text(encoding="utf-8")
        # Semua transisi hanya transform/opacity (GPU-friendly).
        for decl in re.findall(r"transition:([^;}]+)", css):
            if "none" in decl:
                continue
            decl = re.sub(r"cubic-bezier\([^)]*\)", "ease", decl)
            for part in decl.split(","):
                prop = part.strip().split()[0]
                self.assertIn(prop, ("transform", "opacity"), decl)
            for dur in re.findall(r"([0-9.]+)(ms|s)\b", decl):
                ms = float(dur[0]) * (1 if dur[1] == "ms" else 1000)
                self.assertTrue(150 <= ms <= 220, decl)
        # Keyframes hanya opacity/transform; tidak ada blur besar.
        for body in re.findall(r"@keyframes[^{]+\{(.+?)\}\s*\n", css, re.S):
            for prop in re.findall(r"([a-z-]+)\s*:", body):
                self.assertIn(prop, ("opacity", "transform"), body)
        self.assertNotIn("filter:blur", css.replace(" ", ""))
        self.assertIn("prefers-reduced-motion", css)
        self.assertIn("animation:none!important", css.replace(" ", ""))
        self.assertIn("scroll-behavior:smooth", css.replace(" ", ""))
        self.assertIn("fade-slide", css)


    def test_tema_gelap_nav_bawah_menu_dan_composer_pil(self):
        status, _, raw = self._req("/")
        self.assertEqual(status, 200)
        html = raw.decode()
        for marker in ('content="dark"', 'class="bottom-nav"',
                       'data-nav="chat"', 'data-nav="worker"',
                       'data-nav="skill"', 'data-nav="menu"',
                       'id="tab-menu"', 'class="menu-grid"',
                       "Plugin MCP", "Terjadwal", "Chat Project", "Mode Flow", "Template",
                       'id="btn-plus"', 'id="plus-menu"', "Kamera",
                       "Berpikir lebih keras", 'placeholder="Tanya RusaAi"',
                       'id="btn-reasoning"', 'id="reasoning-menu"',
                       'data-reasoning-level="lebih_besar"',
                       'id="attach-input"'):
            self.assertIn(marker, html)
        # 23 Des 2026: pilihan penyedia model besar tanpa API memang
        # bernama ChatGPT/Claude/Gemini (tombol manual di kotak reasoning).
        for marker in ('data-big-provider="chatgpt"',
                       'data-big-provider="claude"',
                       'data-big-provider="gemini"'):
            self.assertIn(marker, html)
        self.assertNotIn('id="btn-voice"', html)
        self.assertNotIn('id="btn-mic"', html)
        # Kotak reasoning DI DALAM kolom chat/composer, sebelum Kirim.
        pill = html.index('class="composer-pill"')
        self.assertLess(pill, html.index('id="btn-plus"'))
        self.assertLess(html.index('id="chat-text"'),
                        html.index('id="btn-reasoning"'))
        self.assertLess(html.index('id="btn-reasoning"'),
                        html.index('id="btn-send"'))
        css = (STATIC / "app.css").read_text(encoding="utf-8")
        self.assertIn("--bg:#000", css.replace(" ", ""))
        self.assertIn(".bottom-nav{position:fixed", css.replace(" ", ""))
        self.assertIn("border-radius:999px", css.replace(" ", ""))
        js = (STATIC / "app.js").read_text(encoding="utf-8")
        for marker in ("Hai, Tuan Muda", "Kita mulai dari mana?",
                       "TIDAK dianalisis model", "answerActions",
                       "bodyNode", "navigator.clipboard",
                       "BLOCKED_NEEDS_BIG_MODEL",
                       "rusaai-reasoning-level", "reasoning_level",
                       "setReasoningLevel", "syncReasoningBox"):
            self.assertIn(marker, js)
        self.assertNotIn("ChatGPT", js)
        self.assertNotIn("SpeechRecognition", js)
        self.assertNotIn("btn-mic", js)

    def test_gzip_dan_etag_304(self):
        status, headers, raw = self._req(
            "/static/app.js", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Encoding"), "gzip")
        self.assertLess(len(raw), (STATIC / "app.js").stat().st_size)
        self.assertEqual(gzip.decompress(raw),
                         (STATIC / "app.js").read_bytes())
        etag = headers.get("ETag")
        self.assertTrue(etag)
        status, headers, raw = self._req(
            "/static/app.js", headers={"If-None-Match": etag})
        self.assertEqual(status, 304)
        self.assertEqual(raw, b"")
        # Tanpa Accept-Encoding: identitas, tetap utuh.
        status, headers, raw = self._req("/static/app.css")
        self.assertEqual(status, 200)
        self.assertIsNone(headers.get("Content-Encoding"))
        self.assertEqual(raw, (STATIC / "app.css").read_bytes())

    def test_chat_tetap_jalan(self):
        status, _, raw = self._req(
            "/api/chat", body={"message": "cek health komponen",
                               "mode": "otomatis", "jalur": "lokal"})
        self.assertEqual(status, 200)
        data = json.loads(raw.decode())
        self.assertTrue(data["answer"])
        self.assertIn("meta", data)


if __name__ == "__main__":
    unittest.main()
