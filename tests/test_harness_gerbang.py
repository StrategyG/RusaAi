# Tes harness penilaian laporan uji + checklist pra-merge main.
# Fixture di tests/fixtures/gerbang/ berlabel FIXTURE TES: hanya
# membuktikan harness/checklist bekerja, BUKAN bukti PC i5/HP nyata
# dan bukan bukti gerbang merge main terpenuhi di dunia nyata.
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures" / "gerbang"
sys.path.insert(0, str(ROOT / "scripts"))
import cek_pra_merge_main  # noqa: E402
import nilai_laporan_uji  # noqa: E402


def _laporan(nama):
    return json.loads((FIX / nama).read_text(encoding="utf-8"))


def _checklist(nama):
    return (FIX / nama).read_text(encoding="utf-8")


class TestNilaiLaporanUji(unittest.TestCase):
    def test_fixture_pass_vonis_pass(self):
        hasil = nilai_laporan_uji.nilai_laporan(
            _laporan("laporan-uji-PASS-fixture-tes.json"),
            _checklist("checklist-hp-PASS-fixture-tes.txt"))
        self.assertEqual(hasil["vonis_gerbang_uji_pc_hp"], "PASS")
        self.assertEqual(hasil["masalah_input"], [])

    def test_fixture_fail_angka_hp_memaksa_fail(self):
        # Chat HP 2,4 dtk ditulis PASS: angka di atas ambang 1,5 dtk
        # harus memaksa FAIL; token TIDAK DICOBA menjadi NOT_VERIFIED.
        hasil = nilai_laporan_uji.nilai_laporan(
            _laporan("laporan-uji-FAIL-fixture-tes.json"),
            _checklist("checklist-hp-FAIL-fixture-tes.txt"))
        self.assertEqual(hasil["vonis_gerbang_uji_pc_hp"], "FAIL")
        self.assertEqual(hasil["butir_hp_fisik"]["hp_chat"], "FAIL")
        self.assertEqual(hasil["butir_hp_fisik"]["hp_token_salah"],
                         "NOT_VERIFIED")

    def test_pass_tanpa_angka_not_verified(self):
        teks = _checklist("checklist-hp-PASS-fixture-tes.txt").replace(
            "1,2 dtk PASS", "PASS")
        hasil = nilai_laporan_uji.nilai_laporan(
            _laporan("laporan-uji-PASS-fixture-tes.json"), teks)
        self.assertEqual(hasil["butir_hp_fisik"]["hp_chat"],
                         "NOT_VERIFIED")
        self.assertEqual(hasil["vonis_gerbang_uji_pc_hp"],
                         "NOT_VERIFIED")

    def test_vonis_otomatis_tidak_konsisten_ditolak(self):
        laporan = _laporan("laporan-uji-PASS-fixture-tes.json")
        laporan["vonis_otomatis"] = "FAIL"
        hasil = nilai_laporan_uji.nilai_laporan(
            laporan, _checklist("checklist-hp-PASS-fixture-tes.txt"))
        self.assertEqual(hasil["vonis_gerbang_uji_pc_hp"],
                         "NOT_VERIFIED")
        self.assertTrue(hasil["masalah_input"])

    def test_cli_kode_keluar(self):
        for laporan, checklist, kode in (
                ("laporan-uji-PASS-fixture-tes.json",
                 "checklist-hp-PASS-fixture-tes.txt", 0),
                ("laporan-uji-FAIL-fixture-tes.json",
                 "checklist-hp-FAIL-fixture-tes.txt", 1)):
            proc = subprocess.run(
                [sys.executable, str(ROOT / "scripts" /
                                     "nilai_laporan_uji.py"),
                 str(FIX / laporan), str(FIX / checklist), "--json"],
                capture_output=True, text=True)
            self.assertEqual(proc.returncode, kode, proc.stdout)
            self.assertIn("vonis_gerbang_uji_pc_hp", proc.stdout)


class TestCekPraMergeMain(unittest.TestCase):
    def _bukti(self):
        return _laporan("bukti-github-fixture-tes.json")

    def test_semua_gerbang_pass_dengan_persetujuan(self):
        hasil = cek_pra_merge_main.cek(
            self._bukti(),
            _laporan("laporan-uji-PASS-fixture-tes.json"),
            _checklist("checklist-hp-PASS-fixture-tes.txt"),
            persetujuan=True)
        self.assertEqual(hasil["vonis_pra_merge_main"], "PASS")
        self.assertTrue(hasil["boleh_merge"])

    def test_tanpa_persetujuan_not_verified(self):
        hasil = cek_pra_merge_main.cek(
            self._bukti(),
            _laporan("laporan-uji-PASS-fixture-tes.json"),
            _checklist("checklist-hp-PASS-fixture-tes.txt"),
            persetujuan=False)
        self.assertEqual(hasil["vonis_pra_merge_main"], "NOT_VERIFIED")
        self.assertFalse(hasil["boleh_merge"])

    def test_uji_fail_menolak_merge(self):
        hasil = cek_pra_merge_main.cek(
            self._bukti(),
            _laporan("laporan-uji-FAIL-fixture-tes.json"),
            _checklist("checklist-hp-FAIL-fixture-tes.txt"),
            persetujuan=True)
        self.assertEqual(hasil["vonis_pra_merge_main"], "FAIL")
        self.assertFalse(hasil["boleh_merge"])

    def test_tree_beda_dan_main_berubah_fail(self):
        bukti = copy.deepcopy(self._bukti())
        bukti["basis"]["tree"] = "0" * 40
        bukti["main_sha"] = "1" * 40
        hasil = cek_pra_merge_main.cek(
            bukti, _laporan("laporan-uji-PASS-fixture-tes.json"),
            _checklist("checklist-hp-PASS-fixture-tes.txt"),
            persetujuan=True)
        self.assertEqual(hasil["gerbang"]["tree_pr_sama_basis"], "FAIL")
        self.assertEqual(hasil["gerbang"]["main_dan_arsip_utuh"], "FAIL")
        self.assertFalse(hasil["boleh_merge"])

    def test_cli_kode_keluar(self):
        dasar = [sys.executable,
                 str(ROOT / "scripts" / "cek_pra_merge_main.py"),
                 "--bukti", str(FIX / "bukti-github-fixture-tes.json"),
                 "--laporan",
                 str(FIX / "laporan-uji-PASS-fixture-tes.json"),
                 "--checklist",
                 str(FIX / "checklist-hp-PASS-fixture-tes.txt"), "--json"]
        proc = subprocess.run(dasar + ["--persetujuan-merge-main"],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        proc = subprocess.run(dasar, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2, proc.stdout)


if __name__ == "__main__":
    unittest.main()
