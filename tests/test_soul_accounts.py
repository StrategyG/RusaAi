import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from rusa_ai.accounts import AccountRegistry
from rusa_ai.redact import redact, mask_email
from rusa_ai.soul import load_soul, load_context, append_memory


class SoulAccountsTest(unittest.TestCase):
    def test_account_no_secret(self):
        with tempfile.TemporaryDirectory() as td:
            tmp_dir = Path(td)
            r = AccountRegistry(str(tmp_dir / "a.json"))
            out = r.register("utama", "user@example.com", "flow")
            self.assertIs(out["password_stored"], False)
            self.assertNotIn("user@", str(out))
            with self.assertRaises(ValueError):
                r.register("x", "a@b.com", "flow", password="rahasia")
            with self.assertRaises(ValueError):
                r.register("x", "a@b.com", "flow", token="abc")
            self.assertNotIn("rahasia", (tmp_dir / "a.json").read_text())
            self.assertEqual(r.list_masked()[0]["email_masked"], "u***@example.com")

    def test_redact(self):
        s = redact("mail user@example.com token=abc123 Bearer xyzxyzxyzxyz")
        self.assertNotIn("user@example", s)
        self.assertNotIn("abc123", s)

    def test_soul_configurable(self):
        s = load_soul()
        self.assertEqual(s["name"], "RusaAi")
        self.assertIn("orchestrator", s["role"])
        ctx = load_context()
        self.assertIn("soul", ctx)

    def test_memory_rejects_secret(self):
        with self.assertRaises(ValueError):
            append_memory("password=hunter2")


if __name__ == '__main__':
    unittest.main()
