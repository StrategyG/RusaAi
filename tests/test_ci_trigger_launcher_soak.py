# Regresi: CI trigger branch basis+main, launcher satu klik, soak helper.
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import soak_proxy_vm  # noqa: E402


class CiTriggerLauncherSoakTest(unittest.TestCase):
    def test_ci_trigger_mencakup_basis_main_dan_pr(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        salinan = (ROOT / "docs/ci-workflow.yml").read_text(encoding="utf-8")
        # Salinan docs wajib lengkap: itu jalur pasang web UI pemilik bila
        # push .github/workflows/ ditolak scope token (terbukti 23 Des:
        # HTTP 404 dengan workflow, sukses tanpa). Sesudah terpasang,
        # kedua file harus identik; sebelum itu .github lama yang dikenal.
        self.assertIn("pull_request:", salinan)
        for branch in ('"main"', '"StrategyG/RusaAi"', '"feat/**"'):
            self.assertIn(branch, salinan)
        if ci != salinan:
            self.assertIn('"feat/**", "fix/**", "integrasi-**"', ci)

    def test_launcher_cek_python_uji_dan_lan(self):
        for rel in ("JALANKAN-APLIKASI.bat", "webapp/JALANKAN-APLIKASI.bat"):
            bat = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("sys.version_info >= (3,10)", bat)
            self.assertIn("uji_pc_hp.py --cepat", bat)
            self.assertIn("-m webapp --lan", bat)
            self.assertIn("HP (Wi-Fi sama)", bat)

    def test_instruksi_hp_singkat_dan_formulir_ada(self):
        singkat = (ROOT / "docs/UJI-HP-LAN-SINGKAT.md").read_text(
            encoding="utf-8")
        self.assertLessEqual(len(singkat.strip().splitlines()), 10)
        formulir = (ROOT / "LAPORAN-HASIL-UJI.txt").read_text(
            encoding="utf-8")
        self.assertIn("laporan-uji.json", formulir)
        self.assertIn("JANGAN tulis kata sandi", formulir)

    def test_soak_percentile_dan_laporan_proxy_berlabel(self):
        self.assertEqual(soak_proxy_vm.percentile([1, 2, 3, 4], 50), 2)
        self.assertEqual(soak_proxy_vm.percentile([1, 2, 3, 4], 95), 4)
        self.assertIsNone(soak_proxy_vm.percentile([], 95))
        laporan = (ROOT / "docs/SOAK-PROXY-VM-2026-12-23.json").read_text(
            encoding="utf-8")
        self.assertIn("BUKAN bukti PC i5", laporan)


if __name__ == "__main__":
    unittest.main()
