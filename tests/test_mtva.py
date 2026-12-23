"""Tes MTVA terintegrasi (seeded/fake berlabel tes, bukan bukti pasar)."""
import unittest
from webapp import features, mtva

BUKTI_KUAT = [
    {"coverage": 1.0, "reliability": 0.95, "age_days": 10, "source": "a"},
    {"coverage": 0.9, "reliability": 0.9, "age_days": 30, "source": "b"},
]
BUKTI_SEDANG = [{"coverage": 0.6, "reliability": 0.6, "age_days": 100,
                 "source": "a"}]


class MtvaEngineTest(unittest.TestCase):
    def test_bayesian_posterior_dan_interval(self):
        t = mtva.BayesianTrust()
        self.assertAlmostEqual(t.mean, 0.5)
        t.update(True); t.update(True)
        self.assertGreater(t.mean, 0.5)
        lo, hi = t.credible_interval()
        self.assertLessEqual(lo, t.mean); self.assertGreaterEqual(hi, t.mean)
        t2 = mtva.BayesianTrust(); t2.update(False); t2.update(False)
        self.assertLess(t2.mean, 0.5)

    def test_monte_carlo_tanpa_bukti_nol_dan_reproduksibel(self):
        self.assertEqual(mtva.monte_carlo_acceptance(0.5, 0.0), 0.0)
        a = mtva.monte_carlo_acceptance(0.8, 0.9)
        self.assertEqual(a, mtva.monte_carlo_acceptance(0.8, 0.9))
        self.assertGreater(a, 0.5)

    def test_game_theory_nash_jujur_verifikasi(self):
        g = mtva.agent_game()
        self.assertIn(("jujur_berbukti", "verifikasi"), g["nash"])
        m = mtva.payoff_matrix()
        self.assertLess(m[("mengarang", "verifikasi")], 0)

    def test_deterministic_rules(self):
        self.assertEqual(mtva.deterministic_rules(
            {"nilai": 5, "min": 0, "max": 10, "tanggal": "2026-12-24"}),
            (2, 2, []))
        lulus, total, gagal = mtva.deterministic_rules(
            {"nilai": 99, "max": 10, "tanggal": "bukan-tanggal"})
        self.assertEqual((lulus, total), (0, 2)); self.assertEqual(len(gagal), 2)

    def test_evidence_score(self):
        self.assertEqual(mtva.evidence_score(None)["score"], 0.0)
        kuat = mtva.evidence_score(BUKTI_KUAT)
        self.assertGreater(kuat["score"], 0.8)
        self.assertEqual(kuat["independent_sources"], 2)

    def test_hmac_attestation(self):
        payload = {"klaim": "uji", "verifier": "tes"}
        sig = mtva.sign_attestation(payload, key="kunci-uji-saja")
        self.assertTrue(mtva.verify_attestation(payload, sig,
                                                key="kunci-uji-saja"))
        self.assertFalse(mtva.verify_attestation(
            {"klaim": "diubah"}, sig, key="kunci-uji-saja"))
        self.assertFalse(mtva.verify_attestation(payload, "",
                                                 key="kunci-uji-saja"))

    def test_calibration(self):
        c = mtva.calibration([(0.9, 1), (0.8, 1), (0.2, 0), (0.1, 0)])
        self.assertLess(c["brier"], 0.05)
        self.assertEqual(c["false_accept_rate"], 0.0)
        buruk = mtva.calibration([(0.9, 0), (0.1, 1)])
        self.assertGreater(buruk["brier"], 0.5)
        self.assertEqual(buruk["false_accept_rate"], 1.0)

    def test_audit_sqlite(self):
        repo = mtva.AuditRepository()
        rid = repo.record("ABSTAIN", 0.2, {"alasan": "tanpa bukti"})
        row = repo.get(rid)
        self.assertEqual(row["decision"], "ABSTAIN")
        self.assertEqual(row["detail"]["alasan"], "tanpa bukti")
        self.assertIsNone(repo.get(9999))
        repo.close()


class MtvaGateTest(unittest.TestCase):
    def test_faktual_tanpa_bukti_abstain_ditahan(self):
        for q in ("Siapa penulis novel itu?",
                  "Apa isi Pasal 1 UU Nomor 999 Tahun 2099?",
                  "Gunung tertinggi di Indonesia apa?",
                  "Kapan Indonesia menjuarai Piala Dunia?"):
            d = mtva.decide(q)
            self.assertEqual(d["decision"], "ABSTAIN", q)

    def test_nonfaktual_lolos(self):
        for q in ("Jelaskan fotosintesis dalam 2 kalimat",
                  "Buat rencana belajar Python 7 hari", "Halo"):
            self.assertEqual(mtva.decide(q)["decision"], "ACCEPT", q)

    def test_hitung_deterministik_accept(self):
        d = mtva.decide("berapa 17 + 25?")
        self.assertEqual(d["decision"], "ACCEPT")
        self.assertIn("= 42", d["deterministik"])

    def test_bukti_sedang_verify_kuat_attestation_accept(self):
        q = "Siapa presiden pertama Indonesia?"
        self.assertEqual(mtva.decide(q, evidence=BUKTI_SEDANG)["decision"],
                         "VERIFY")
        payload = {"klaim": q}
        sig = mtva.sign_attestation(payload, key="kunci-uji-saja")
        import os
        lama = os.environ.get("RUSAAI_VERIFIER_HMAC_KEY")
        os.environ["RUSAAI_VERIFIER_HMAC_KEY"] = "kunci-uji-saja"
        try:
            self.assertEqual(mtva.decide(
                q, evidence=BUKTI_KUAT,
                attestation=(payload, sig))["decision"], "ACCEPT")
            self.assertEqual(mtva.decide(
                q, evidence=BUKTI_KUAT,
                attestation=(payload, "palsu"))["decision"], "REJECT")
        finally:
            if lama is None:
                os.environ.pop("RUSAAI_VERIFIER_HMAC_KEY", None)
            else:
                os.environ["RUSAAI_VERIFIER_HMAC_KEY"] = lama

    def test_wiring_chat_menahan_jawaban_faktual(self):
        ans, src = features.generate_chat_answer(
            "Siapa penulis novel karangan itu?", "fallback")
        self.assertEqual(src, "mtva_abstain")
        self.assertIn("Saya tidak tahu", ans)
        ans, src = features.generate_chat_answer("hitung 8 x 9", "fallback")
        self.assertEqual(src, "matematika_deterministik")
        self.assertIn("= 72", ans)


if __name__ == "__main__":
    unittest.main()
