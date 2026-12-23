"""Tes pagar CI PP-01/PP-02 termasuk uji negatif: pagar harus menggagalkan."""
import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "cek_pagar_ci", ROOT / "scripts" / "cek_pagar_ci.py")
pagar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pagar)

CONFIG = {"min_tests": 1, "allow_skip": [], "required_e2e": [],
          "static_scan_allow": []}


def make_root(tmp, test_files=None, runtime_files=None):
    root = pathlib.Path(tmp)
    (root / "tests").mkdir()
    (root / "ci").mkdir()
    for name, body in (test_files or {}).items():
        (root / "tests" / name).write_text(body, encoding="utf-8")
    for rel, body in (runtime_files or {}).items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return root


class PagarCiNegatifTest(unittest.TestCase):
    def test_ratchet_di_bawah_minimum_gagal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp)
            problems = pagar.check(root, dict(CONFIG, min_tests=999), ids=["a.b"])
            self.assertTrue(any("ratchet" in p for p in problems), problems)

    def test_file_tes_yatim_gagal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, {"test_yatim.py": "def test_x():\n    pass\n"})
            problems = pagar.check(root, CONFIG, ids=["test_lain.K.test_a"])
            self.assertTrue(any("yatim" in p for p in problems), problems)

    def test_skip_tanpa_allow_skip_gagal(self):
        body = ("import unittest\nclass K(unittest.TestCase):\n"
                "    def test_a(self):\n        self." + "skip" + "Test('x')\n")
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, {"test_skip.py": body})
            problems = pagar.check(root, CONFIG, ids=["test_skip.K.test_a"])
            self.assertTrue(any("ALLOW_SKIP" in p for p in problems), problems)

    def test_skip_beralasan_lolos(self):
        body = ("import unittest\nclass K(unittest.TestCase):\n"
                "    def test_a(self):\n        self." + "skip" + "Test('x')\n")
        config = dict(CONFIG, allow_skip=[
            {"file": "tests/test_skip.py", "reason": "platform"}])
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, {"test_skip.py": body})
            self.assertEqual(
                pagar.check(root, config, ids=["test_skip.K.test_a"]), [])

    def test_wiring_e2e_hilang_gagal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp)
            config = dict(CONFIG, required_e2e=["LanWiringTest"])
            problems = pagar.check(root, config, ids=["a.b"])
            self.assertTrue(any("e2e" in p for p in problems), problems)

    def test_static_scan_path_vps_baru_gagal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, runtime_files={
                "webapp/baru.py": "X = '/srv/" + "vps_data/state.json'\n"})
            problems = pagar.check(root, CONFIG, ids=["a.b"])
            self.assertTrue(any("static scan" in p for p in problems), problems)

    def test_static_scan_bind_publik_baru_gagal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, runtime_files={
                "rusa_ai/baru.py": "HOST = '0.0." + "0.0'\n"})
            problems = pagar.check(root, CONFIG, ids=["a.b"])
            self.assertTrue(any("static scan" in p for p in problems), problems)


class PagarCiRepoTest(unittest.TestCase):
    def test_repo_sendiri_lolos_pagar(self):
        self.assertEqual(pagar.check(ROOT), [])

    def test_floor_minimum_269(self):
        config = json.loads((ROOT / "ci" / "test_floor.json").read_text())
        self.assertGreaterEqual(config["min_tests"], 269)


if __name__ == "__main__":
    unittest.main()
