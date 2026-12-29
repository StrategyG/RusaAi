"""Scanner covers Android and Colab; test/comment cannot hide credential pattern."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
spec=importlib.util.spec_from_file_location("qc_secret_scan",Path(__file__).resolve().parents[1]/"scripts/cek_rahasia.py")
scan=importlib.util.module_from_spec(spec);spec.loader.exec_module(scan)
class TestProductionSecretScanner(unittest.TestCase):
    def test_scans_android_colab_and_ignores_only_exact_placeholder(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            # Synthetic strings assembled locally, never real credentials.
            (root/"Code.java").write_text('// test '+ 'sk-'+'a'*28+'\n')
            (root/"notebook.ipynb").write_text('{"source":["'+ 'ghp_'+'B'*36+'"]}')
            (root/"app.kts").write_text('password = "random'+'XYZ0123456789" // test\n')
            (root/"settings.xml").write_text('secret = "placeholder-owner"\n')
            findings=scan.scan(root)
            assert len(findings)==3,findings
            assert any("Code.java" in f for f in findings)
            assert any("notebook.ipynb" in f for f in findings)
            assert any("app.kts" in f for f in findings)
            assert all("settings.xml" not in f for f in findings)
