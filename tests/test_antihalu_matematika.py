"""Tes gerbang anti-halu matematika (fake/seeded, bukan bukti pasar)."""
import unittest
from webapp import antihalu
class AntiHaluTest(unittest.TestCase):
    def test_bayesian_naik_turun(self):
        t = antihalu.BayesianTrust(); a = t.mean; t.update(True); self.assertGreater(t.mean, a)
        t.update(False); t.update(False); self.assertLess(t.mean, a)
    def test_monte_carlo_reproduksibel_dan_kepercayaan_menurunkan(self):
        self.assertEqual(antihalu.monte_carlo_halu(), antihalu.monte_carlo_halu())
        self.assertLess(antihalu.monte_carlo_halu(kepercayaan=0.9),
                        antihalu.monte_carlo_halu(kepercayaan=0.1))
    def test_hitung_deterministik(self):
        self.assertIn("= 42", antihalu.deterministic_arithmetic("berapa 17 + 25?"))
        self.assertIn("= 72", antihalu.deterministic_arithmetic("hitung 8 x 9"))
        self.assertIsNone(antihalu.deterministic_arithmetic("siapa presiden pertama?"))
        self.assertIsNone(antihalu.deterministic_arithmetic("__import__('os')"))
    def test_gate_label_faktual(self):
        g = antihalu.gate("Siapa penulis novel karangan itu?")
        self.assertTrue(g["faktual"]); self.assertIn("peluang_halu", g)
    def test_prompt_abstain(self):
        self.assertIn("Saya tidak tahu", antihalu.SYSTEM_PROMPT)
        self.assertIn("dilarang mengarang", antihalu.SYSTEM_PROMPT)
if __name__ == "__main__": unittest.main()
