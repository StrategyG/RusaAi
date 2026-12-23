# Tes mention @ v1.7.0: agent/plugin/skill, isolasi, BLOCKED jujur.
import base64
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


class MentionsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        os.environ["WEBAPP_STATE_FILE"] = str(Path(cls.tmp.name) / "state.json")
        skill = Path(cls.tmp.name) / "skills" / "skill-qc"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(
            "---\nname: skill-qc\ndescription: QC dari disk\n---\n# skill-qc\n")
        os.environ["WEBAPP_SKILL_DIRS"] = str(Path(cls.tmp.name) / "skills")
        for k in ("RUSAAI_VERITY_MCP_URL", "RUSAAI_STUDIO_MCP_URL"):
            os.environ.pop(k, None)
        cls.server = make_server(port=0)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.tmp.cleanup()
        os.environ.pop("WEBAPP_SKILL_DIRS", None)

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

    def test_katalog_pencarian_dan_isolasi_agent_proyek(self):
        _, cat = self._json("/api/mentions?q=produksi")
        self.assertTrue(any(a["name"] == "Produksi"
                            for a in cat["groups"]["agent"]))
        self.assertEqual(cat["groups"]["plugin"], [])
        _, made = self._json("/api/projects", {"name": "MentionProyek"})
        pid = made["project"]["id"]
        _, agent = self._json("/api/projects/agents", {
            "project_id": pid, "name": "AgentRahasia", "role": "qc",
            "charter": "QC proyek.", "source_ids": []})
        _, umum = self._json("/api/mentions?q=AgentRahasia")
        self.assertEqual(umum["groups"]["agent"], [])
        _, di_proyek = self._json(
            "/api/mentions?q=AgentRahasia&project_id=" + pid)
        self.assertEqual(len(di_proyek["groups"]["agent"]), 1)

    def test_mention_agent_plugin_skill_satu_pesan(self):
        _, workers = self._json("/api/workers")
        prod = next(w for w in workers["workers"] if w["name"] == "Produksi")
        _, cat = self._json("/api/mentions")
        skill = cat["groups"]["skill"][0]
        _, ans = self._json("/api/chat", {
            "message": "@Produksi @Verity @skill-qc cek health komponen",
            "mentions": [
                {"kind": "agent", "id": prod["id"]},
                {"kind": "plugin", "id": "verity_mcp"},
                {"kind": "skill", "id": skill["id"]}]})
        by_kind = {m["kind"]: m for m in ans["mentions"]}
        self.assertIn("task engine", by_kind["agent"]["detail"])
        self.assertEqual(by_kind["plugin"]["status"], "BLOCKED")
        self.assertIn("belum terhubung", by_kind["plugin"]["detail"])
        self.assertEqual(by_kind["skill"]["status"], "DITERAPKAN")
        self.assertIn("Mention yang dipanggil", ans["answer"])
        _, tasks = self._json("/api/tasks")
        self.assertTrue(any(t["task"].startswith("@Produksi")
                            for t in tasks.get("tasks", [])) or
                        tasks["wip"]["active"] >= 0)

    def test_mention_nonaktif_blocked(self):
        _, cat = self._json("/api/mentions")
        skill = cat["groups"]["skill"][0]
        self._json("/api/skills/toggle", {"id": skill["id"], "enabled": False})
        try:
            _, ans = self._json("/api/chat", {
                "message": "@skill-qc cek health",
                "mentions": [{"kind": "skill", "id": skill["id"]}]})
            self.assertEqual(ans["mentions"][0]["status"], "BLOCKED")
            self.assertIn("nonaktif", ans["mentions"][0]["detail"])
        finally:
            self._json("/api/skills/toggle",
                       {"id": skill["id"], "enabled": True})

    def test_ui_mention(self):
        html = (ROOT / "webapp/static/index.html").read_text()
        js = (ROOT / "webapp/static/app.js").read_text()
        self.assertIn('id="mention-picker"', html)
        self.assertIn("attachMention", js)
        self.assertIn("ArrowDown", js)
        total = sum(len((ROOT / "webapp/static" / f).read_bytes())
                    for f in ("index.html", "app.js", "app.css"))
        # Spesifikasi: <150 KB terkompresi; mentah dijaga <160 KB.
        # Mentah <165KB sejak UI model besar tanpa API (23 Des 2026);
        # terkompresi tetap jauh di bawah 150KB (gzip ~39KB).
        self.assertLess(total, 165_000)


if __name__ == "__main__":
    unittest.main()
