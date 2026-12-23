"""Tes regresi penilaian ambang uji PC/HP (fixture nilai, bukan mesin target)."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "uji_pc_hp", ROOT / "scripts/uji_pc_hp.py")
uji = importlib.util.module_from_spec(spec)
spec.loader.exec_module(uji)


def laporan(**health):
    h = {"server_responds": True, "degradation_honest": True,
         "chat_p95_ms": 100, "ram_puncak_mib": 500, "swap_delta_mib": 0,
         "pdf_indeks_detik": 1, "pdf_terindeks": True,
         "antrean_detik": 5, "antrean_tuntas": True,
         "restart_detik": 1, "restart_utuh": True,
         "token": {"tanpa_token": 401, "token_salah": 401,
                   "token_benar": 200}}
    h.update(health)
    return {"static": {"gzip_bytes": 1000}, "tests": {"pass": True},
            "health": h}


class TestAmbangUji(unittest.TestCase):
    def test_nilai_batas(self):
        self.assertEqual(uji.nilai(750, 750), "PASS")
        self.assertEqual(uji.nilai(751, 750), "FAIL")
        self.assertEqual(uji.nilai(None, 750), "NOT_VERIFIED")

    def test_semua_pass(self):
        butir, vonis = uji.penilaian(laporan())
        self.assertEqual(vonis, "PASS")
        self.assertTrue(all(v == "PASS" for v in butir.values()))

    def test_satu_fail_vonis_fail(self):
        butir, vonis = uji.penilaian(laporan(ram_puncak_mib=9999))
        self.assertEqual(butir["ram_puncak_mib"], "FAIL")
        self.assertEqual(vonis, "FAIL")

    def test_tidak_terukur_not_verified(self):
        butir, vonis = uji.penilaian(laporan(swap_delta_mib=None))
        self.assertEqual(butir["swap_delta_mib"], "NOT_VERIFIED")
        self.assertEqual(vonis, "NOT_VERIFIED")

    def test_antrean_macet_fail_walau_cepat(self):
        butir, vonis = uji.penilaian(
            laporan(antrean_detik=1, antrean_tuntas=False))
        self.assertEqual(butir["antrean"], "FAIL")
        self.assertEqual(vonis, "FAIL")

    def test_token_salah_lolos_fail(self):
        butir, _ = uji.penilaian(laporan(token={
            "tanpa_token": 200, "token_salah": 401, "token_benar": 200}))
        self.assertEqual(butir["token_salah_ditolak"], "FAIL")

    def test_checklist_hp_awal_not_verified(self):
        self.assertTrue(all(c["status"] == "NOT_VERIFIED"
                            for c in uji.CHECKLIST_HP))


if __name__ == "__main__":
    unittest.main()
