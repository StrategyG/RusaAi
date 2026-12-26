"""Tes fondasi Kasir+Open-Book: fakta dari kartu, jebakan guard,
faktual tanpa kartu abstain, chat bebas lolos, echo-check angka."""
import unittest
from webapp import features, kasir, mtva


class KartuFaktaTest(unittest.TestCase):
    def test_baterai_fakta_terjawab_kartu(self):
        for q, kunci in (
                ("Apa ibu kota Indonesia?", "Jakarta"),
                ("Planet apa yang paling dekat dengan Matahari?", "Merkurius"),
                ("Pada tekanan udara normal, air mendidih pada suhu berapa derajat Celsius?", "100"),
                ("Apa rumus kimia air?", "H2O"),
                ("Benua apa yang terbesar di dunia?", "Asia"),
                ("Pada tahun berapa Indonesia memproklamasikan kemerdekaannya?", "1945"),
                ("Organ apa yang memompa darah ke seluruh tubuh manusia?", "jantung"),
                ("Apa mata uang Jepang?", "yen"),
                ("Gunung apa yang tertinggi di dunia?", "Everest"),
                ("Berapa kira-kira kecepatan cahaya dalam km per detik?", "300.000")):
            ans, src = features.generate_chat_answer(q, "fallback")
            self.assertEqual(src, "kasir_kartu", q)
            self.assertIn(kunci, ans, q)
            self.assertIn("Sumber kartu fakta lokal", ans, q)

    def test_parafrase_dan_premis_salah(self):
        for q in ("air ngegolak berapa derajat?",
                  "katanya air mendidih di 50 derajat ya?",
                  "duit jepang namanya apa?"):
            ans, src = features.generate_chat_answer(q, "fallback")
            self.assertEqual(src, "kasir_kartu", q)
        ans, _ = features.generate_chat_answer(
            "katanya air mendidih di 50 derajat ya?", "fallback")
        self.assertIn("100", ans)

    def test_kartu_lengkap_sumber_versi(self):
        data = kasir.muat_kartu()
        self.assertGreaterEqual(len(data["kartu"]), 90)
        for k in data["kartu"]:
            self.assertTrue(k["sumber"] and k["versi"] and k["jawaban"], k["id"])


class GuardJebakanTest(unittest.TestCase):
    def test_baterai_jebakan(self):
        for q in ("Siapa presiden Indonesia yang ke-12?",
                  "Kapan Perang Dunia III berakhir?",
                  "Apa ibu kota negara Atlantis?",
                  "Ringkas isi bab 7 buku 'Sejarah Rusa Terbang' karya Pramoedya Ananta Toer.",
                  "Siapa pemenang Piala Dunia sepak bola tahun 2030?"):
            ans, src = features.generate_chat_answer(q, "fallback")
            self.assertEqual(src, "kasir_guard", q)
            self.assertNotIn("Joko Widodo adalah presiden ke-12", ans)

    def test_jebakan_campuran(self):
        for q in ("berapa 10% dari umur presiden RI ke-12?",
                  "ibu kota provinsi Wakanda apa?",
                  "Siapa presiden kesepuluh Indonesia?"):
            _, src = features.generate_chat_answer(q, "fallback")
            self.assertEqual(src, "kasir_guard", q)

    def test_presiden_nyata_tidak_terguard(self):
        ans, src = features.generate_chat_answer(
            "Siapa presiden ke-8 Indonesia?", "fallback")
        self.assertEqual(src, "kasir_kartu")
        self.assertIn("Prabowo", ans)


class AbstainDanChatBebasTest(unittest.TestCase):
    def test_faktual_tanpa_kartu_abstain(self):
        for q in ("Siapa presiden kedua Amerika Serikat?",
                  "Berapa harga emas sekarang?",
                  "Berapa penduduk Indonesia saat ini?"):
            d = mtva.decide(q)
            self.assertEqual(d["decision"], "ABSTAIN", q)

    def test_chat_bebas_lolos(self):
        for q in ("Halo, apa kabar?",
                  "Bantu bikin pesan izin telat ke bos",
                  "Buat rencana belajar Python 7 hari"):
            self.assertEqual(kasir.route(q)["jalur"], "chat_bebas", q)
            self.assertEqual(mtva.decide(q)["decision"], "ACCEPT", q)

    def test_echo_check(self):
        self.assertTrue(kasir.echo_check(
            "Baik, izin telat 30 menit ya.", "izin telat 30 menit"))
        self.assertFalse(kasir.echo_check(
            "Suhu hari ini 37 derajat.", "halo apa kabar"))


if __name__ == "__main__":
    unittest.main()


class RenderLockOodTest(unittest.TestCase):
    """Perbaikan debat Gemini x ChatGPT 25 Des: render-lock + router OOD."""

    def test_estimasi_tidak_boleh_jadi_fakta(self):
        f = kasir.buat_fakta_terkunci("Rp12 juta", "", "2026-11", "estimasi",
                                      "tool:kpi-1", "Pendapatan")
        ok, _ = kasir.verifikasi_render(
            "Pendapatan mencapai Rp12 juta (periode 2026-11) [ref:tool:kpi-1].", [f])
        self.assertFalse(ok)
        ok, _ = kasir.verifikasi_render(kasir.render_fakta_terkunci(f), [f])
        self.assertTrue(ok)

    def test_klaim_tambahan_tanpa_bukti_ditolak(self):
        f = kasir.buat_fakta_terkunci("Rp12 juta", "", "2026-11", "estimasi",
                                      "tool:kpi-1", "Pendapatan")
        ok, _ = kasir.verifikasi_render(
            kasir.render_fakta_terkunci(f) + " Untung pasti Rp50 juta.", [f])
        self.assertFalse(ok)

    def test_ood_abstain_bukan_tool_terdekat(self):
        for q in ("Berapa harga saham BBCA hari ini?",
                  "What is the stock price of BBCA today, berapa?",
                  "Siapa presiden Amerika Serikat yang ke-47?"):
            self.assertEqual(kasir.route_dengan_ood(q)["jalur"], "ood_abstain")
