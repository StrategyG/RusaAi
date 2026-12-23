# Tes webapp v1.2.0: chat deterministik, plugin MCP eksternal, skill lokal.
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


class WebAppChatTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        skill = root / "skills" / "contoh-skill"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(
            "---\nname: Contoh Skill Uji\ndescription: Skill fixture untuk tes webapp.\n"
            "---\n# Contoh Skill Uji\n\nIsi ringkasan skill fixture yang cukup panjang.\n",
            encoding="utf-8")
        os.environ["WEBAPP_STATE_FILE"] = str(root / "state.json")
        os.environ["WEBAPP_SKILL_DIRS"] = str(root / "skills")
        for var in ("RUSAAI_VERITY_MCP_URL", "RUSAAI_STUDIO_MCP_URL"):
            os.environ.pop(var, None)
        cls.server = make_server(port=0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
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

    def test_index_chat_plugin_skill(self):
        url = "http://127.0.0.1:%d/" % self.port
        with urllib.request.urlopen(url, timeout=10) as res:
            html = res.read().decode()
        for marker in ("tab-chat", "Plugin MCP (layanan terpisah di VPS)",
                       "tab-skill", "tab-dashboard", "chat-history",
                       "localStorage"):
            self.assertIn(marker, html)
        self.assertNotIn("https://", html)

    def test_chat_allow_routing_policy(self):
        status, r = self._json("/api/chat", {
            "message": "cek health komponen", "mode": "otomatis"})
        self.assertEqual(status, 200)
        self.assertEqual(r["meta"]["tier"], "T0")
        self.assertEqual(r["meta"]["verdict"], "DIIZINKAN")
        self.assertEqual(r["meta"]["tool"], "verity_health")
        self.assertIn("deterministik", r["answer_kind"])
        self.assertIn("NOT VERIFIED", r["model_local"]["status"] +
                      r["answer"])

    def test_chat_deny_berbahaya(self):
        status, r = self._json("/api/chat", {
            "message": "push ke main sekarang", "mode": "otomatis"})
        self.assertEqual(status, 200)
        self.assertEqual(r["meta"]["tier"], "T4")
        self.assertEqual(r["meta"]["verdict"], "DITOLAK")

    def test_chat_input_invalid_dan_secret_redaksi(self):
        status, _ = self._json("/api/chat", {"message": "", "mode": "otomatis"})
        self.assertEqual(status, 400)
        status, _ = self._json("/api/chat", {
            "message": "x" * 2001, "mode": "otomatis"})
        self.assertEqual(status, 400)
        status, r = self._json("/api/chat", {
            "message": "cek health token=rahasia123456", "mode": "routing"})
        self.assertEqual(status, 200)
        self.assertNotIn("rahasia123456", json.dumps(r))

    def test_plugin_toggle_berpengaruh(self):
        status, r = self._json("/api/plugins")
        self.assertEqual(status, 200)
        ids = {p["id"]: p for p in r["plugins"]}
        self.assertIn("verity_mcp", ids)
        self.assertIn("zero_cost_studio_mcp", ids)
        self.assertIn("terpisah", ids["verity_mcp"]["kind"])
        self.assertEqual(ids["verity_mcp"]["status"], "NOT VERIFIED")
        status, _ = self._json("/api/plugins/toggle",
                               {"id": "verity_mcp", "enabled": False})
        self.assertEqual(status, 200)
        try:
            _, r = self._json("/api/plugins")
            ids = {p["id"]: p for p in r["plugins"]}
            self.assertFalse(ids["verity_mcp"]["enabled"])
            self.assertEqual(ids["verity_mcp"]["status"], "NONAKTIF")
            _, h = self._json("/api/health")
            self.assertEqual(
                h["deployment"]["verity_mcp"]["status"], "NONAKTIF")
        finally:
            self._json("/api/plugins/toggle",
                       {"id": "verity_mcp", "enabled": True})

    def test_policy_remote_nonaktif_ditolak(self):
        self._json("/api/plugins/toggle",
                   {"id": "zero_cost_studio_mcp", "enabled": False})
        try:
            status, r = self._json("/api/policy-remote",
                                   {"tool": "verity_health", "args": {}})
            self.assertEqual(status, 409)
            self.assertEqual(r["status"], "NONAKTIF")
        finally:
            self._json("/api/plugins/toggle",
                       {"id": "zero_cost_studio_mcp", "enabled": True})

    def test_skill_list_detail_toggle(self):
        status, r = self._json("/api/skills")
        self.assertEqual(status, 200)
        self.assertEqual(r["total"], 1)
        skill = r["skills"][0]
        self.assertEqual(skill["name"], "Contoh Skill Uji")
        self.assertTrue(skill["enabled"])
        status, d = self._json("/api/skills/detail?id=" +
                               urllib.request.quote(skill["id"]))
        self.assertEqual(status, 200)
        self.assertIn("fixture", d["skill"]["summary"])
        status, _ = self._json("/api/skills/toggle",
                               {"id": skill["id"], "enabled": False})
        self.assertEqual(status, 200)
        _, r = self._json("/api/skills?q=contoh")
        self.assertFalse(r["skills"][0]["enabled"])
        status, _ = self._json("/api/skills/detail?id=../etc")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()


class BigModelReasoningTest(WebAppChatTest):
    def test_big_model_blocked_tanpa_env(self):
        for var in ("RUSA_BIG_MODEL_URL", "RUSA_BIG_MODEL",
                    "RUSA_BIG_MODEL_API_KEY"):
            os.environ.pop(var, None)
        status, r = self._json("/api/big-model")
        self.assertEqual(status, 200)
        self.assertEqual(r["big_model"]["status"], "BLOCKED_NEEDS_BIG_MODEL")
        self.assertFalse(r["big_model"]["configured"])
        status, r = self._json("/api/chat", {
            "message": "analisis arsitektur dan strategi routing kompleks",
            "mode": "otomatis", "jalur": "finishing"})
        self.assertEqual(status, 200)
        self.assertEqual(r["reasoning"]["status"], "BLOCKED_NEEDS_BIG_MODEL")
        self.assertEqual(r["reasoning"]["jalur_dipakai"], "lokal")
        self.assertIn("BLOCKED_NEEDS_BIG_MODEL", r["answer"])

    def test_jalur_lokal_tidak_panggil_model_besar(self):
        status, r = self._json("/api/chat", {
            "message": "cek health komponen", "mode": "otomatis",
            "jalur": "lokal"})
        self.assertEqual(status, 200)
        self.assertEqual(r["reasoning"]["jalur_dipakai"], "lokal")
        self.assertEqual(r["meta"]["jalur"], "lokal")

    def test_big_model_status_tidak_bocorkan_kunci(self):
        os.environ["RUSA_BIG_MODEL_URL"] = "https://contoh.invalid/v1/chat/completions"
        os.environ["RUSA_BIG_MODEL"] = "model-uji"
        os.environ["RUSA_BIG_MODEL_API_KEY"] = "kunci-rahasia-uji-123"
        try:
            status, r = self._json("/api/big-model")
            self.assertEqual(status, 200)
            self.assertTrue(r["big_model"]["configured"])
            self.assertEqual(r["big_model"]["model"], "model-uji")
            self.assertNotIn("kunci-rahasia-uji-123", json.dumps(r))
        finally:
            for var in ("RUSA_BIG_MODEL_URL", "RUSA_BIG_MODEL",
                        "RUSA_BIG_MODEL_API_KEY"):
                os.environ.pop(var, None)

    def test_finishing_fixture_http_loopback(self):
        # Fixture loopback OpenAI-compatible: bukti klien/orchestrator,
        # BUKAN bukti model besar nyata terhubung.
        import http.server
        captured = {}

        class Fixture(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                captured["body"] = self.rfile.read(
                    int(self.headers["Content-Length"])).decode()
                payload = {"choices": [{"message": {"content": json.dumps({
                    "answer": "Jawaban finishing fixture.",
                    "reasoning_summary": "Ringkasan reasoning fixture.",
                    "risks": ["risiko fixture"],
                    "next_steps": ["langkah fixture"]})}}]}
                data = json.dumps(payload).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        fixture = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fixture)
        threading.Thread(target=fixture.serve_forever, daemon=True).start()
        try:
            import urllib.request as u
            from rusa_ai.audit import AuditLog
            from rusa_ai.hybrid import HybridOrchestrator

            class FixtureModel:
                def generate(self, prompt, max_tokens=1024, temperature=0.0):
                    req = u.Request(
                        "http://127.0.0.1:%d/v1/chat/completions"
                        % fixture.server_address[1],
                        data=json.dumps({"model": "fixture",
                                         "messages": [{"role": "user",
                                                       "content": prompt}]
                                         }).encode(),
                        headers={"Content-Type": "application/json"},
                        method="POST")
                    with u.urlopen(req, timeout=10) as res:
                        data = json.loads(res.read().decode())
                    return data["choices"][0]["message"]["content"]

            orch = HybridOrchestrator(
                big_model=FixtureModel(),
                audit=AuditLog(os.path.join(self.tmp.name, "audit.jsonl")),
                allow_external=True)
            out = orch.finish(
                "analisis arsitektur strategi kompleks token=rahasia999",
                local_draft="draf lokal")
            self.assertEqual(out["status"], "completed_hybrid")
            self.assertEqual(out["reasoning_summary"],
                             "Ringkasan reasoning fixture.")
            self.assertNotIn("rahasia999", captured["body"])
        finally:
            fixture.shutdown()


class ReasoningLevelTest(WebAppChatTest):
    def test_level_lebih_besar_blocked_jujur_tanpa_env(self):
        for var in ("RUSA_BIG_MODEL_URL", "RUSA_BIG_MODEL",
                    "RUSA_BIG_MODEL_API_KEY"):
            os.environ.pop(var, None)
        status, r = self._json("/api/chat", {
            "message": "analisis arsitektur dan strategi routing kompleks",
            "mode": "otomatis", "reasoning_level": "lebih_besar"})
        self.assertEqual(status, 200)
        self.assertEqual(r["reasoning"]["reasoning_level"], "lebih_besar")
        self.assertEqual(r["reasoning"]["max_tokens"], 4096)
        self.assertEqual(r["reasoning"]["status"], "BLOCKED_NEEDS_BIG_MODEL")
        self.assertEqual(r["reasoning"]["jalur_dipakai"], "lokal")
        self.assertEqual(r["meta"]["reasoning_level"], "lebih_besar")

    def test_level_standar_dan_lokal_dan_invalid(self):
        status, r = self._json("/api/chat", {
            "message": "cek health komponen", "mode": "otomatis",
            "reasoning_level": "standar"})
        self.assertEqual(status, 200)
        self.assertEqual(r["reasoning"]["max_tokens"], 1024)
        status, r = self._json("/api/chat", {
            "message": "cek health komponen", "mode": "otomatis",
            "reasoning_level": "lokal"})
        self.assertEqual(r["reasoning"]["jalur_dipakai"], "lokal")
        self.assertIsNone(r["reasoning"]["max_tokens"])
        status, _ = self._json("/api/chat", {
            "message": "cek health komponen", "mode": "otomatis",
            "reasoning_level": "super"})
        self.assertEqual(status, 400)

    def test_big_model_levels_tanpa_kunci(self):
        os.environ["RUSA_BIG_MODEL_URL"] = "https://contoh.invalid/v1/chat/completions"
        os.environ["RUSA_BIG_MODEL"] = "model-uji-besar"
        os.environ["RUSA_BIG_MODEL_API_KEY"] = "kunci-rahasia-uji-456"
        try:
            status, r = self._json("/api/big-model")
            self.assertEqual(status, 200)
            levels = {x["id"]: x for x in r["big_model"]["reasoning_levels"]}
            self.assertEqual(levels["lebih_besar"]["max_tokens"], 4096)
            self.assertEqual(r["big_model"]["model"], "model-uji-besar")
            self.assertNotIn("kunci-rahasia-uji-456", json.dumps(r))
        finally:
            for var in ("RUSA_BIG_MODEL_URL", "RUSA_BIG_MODEL",
                        "RUSA_BIG_MODEL_API_KEY"):
                os.environ.pop(var, None)
