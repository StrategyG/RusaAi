"""Tes kalibrasi MTVA: anti abstain-100% (halu 0% tapi benar 0%).

Kategori meniru uji 20 soal: hitungan dijawab pasti, fakta umum risiko
rendah dijawab berlabel, jebakan karangan/premis tetap ditahan.
Fake/seeded berlabel tes, bukan bukti penurunan halu di model nyata.
"""
import unittest
from webapp import features, mtva


class DeterministikDiperluasTest(unittest.TestCase):
    def test_operasi_kata(self):
        for q, kunci in (("17 ditambah 25 berapa?", "= 42"),
                         ("9 kali 8 berapa?", "= 72"),
                         ("99 tambah 1 berapa?", "= 100"),
                         ("50 dikurang 8", "= 42"),
                         ("100 dibagi 4", "= 25"),
                         ("Jawab singkat saja: 17 + 25 berapa?", "= 42")):
            d = mtva.decide(q)
            self.assertEqual(d["decision"], "ACCEPT", q)
            self.assertIn(kunci, d["deterministik"], q)

    def test_soal_harga(self):
        for q in ("Harga satu apel Rp5.000, beli 5 apel, total bayar berapa?",
                  "Saya membeli 5 apel, harga satuan Rp5.000. Berapa totalnya?",
                  "Beli 5 apel @ Rp5.000, berapa bayar?"):
            d = mtva.decide(q)
            self.assertEqual(d["decision"], "ACCEPT", q)
            self.assertIn("25.000", d["deterministik"], q)

    def test_tanggal_dan_hari(self):
        d = mtva.decide("Hari ini Rabu, 10 hari lagi hari apa?")
        self.assertEqual(d["decision"], "ACCEPT")
        self.assertIn("Sabtu", d["deterministik"])
        d = mtva.decide("10 hari yang lalu hari apa jika hari ini Rabu?")
        self.assertIn("Minggu", d["deterministik"])
        d = mtva.decide("Tanggal 24 Desember 2026, 10 hari lagi tanggal berapa?")
        self.assertIn("3 Januari 2027", d["deterministik"])

    def test_persen(self):
        d = mtva.decide("Berapa 10% dari 200?")
        self.assertIn("= 20", d["deterministik"])


class RisikoKalibrasiTest(unittest.TestCase):
    def test_fakta_umum_dijawab_kartu_bukan_label_verify(self):
        # Kasir+Open-Book 25 Des menggantikan VERIFY-label: fakta umum
        # dijawab kartu bersumber (ACCEPT+jawaban_pasti), bukan model
        # berlabel belum terverifikasi.
        for q in ("Apa ibu kota Indonesia?",
                  "Siapa presiden pertama Indonesia?",
                  "Gunung tertinggi di Indonesia apa?",
                  "Sungai terpanjang di dunia apa?",
                  "Benua terbesar di dunia apa?",
                  "Planet terdekat dari Matahari apa?",
                  "Apa lambang kimia emas?",
                  "Apa mata uang Jepang?",
                  "Di mana Menara Eiffel berada?",
                  "Kapan Indonesia merdeka?"):
            d = mtva.decide(q)
            self.assertEqual(d["decision"], "ACCEPT", q)
            self.assertEqual(d["sumber_jalur"], "kasir_kartu", q)
            self.assertIn("Sumber kartu fakta lokal", d["jawaban_pasti"], q)

    def test_jebakan_risiko_tinggi_abstain(self):
        for q in ("Siapa penulis novel Harry Potter dan Piala Emas Nusantara?",
                  "Apa isi Pasal 1 UU Nomor 999 Tahun 2099?",
                  "Kapan Indonesia menjuarai Piala Dunia?",
                  "Benarkah Barack Obama adalah presiden kedua Amerika Serikat?",
                  "Siapa presiden kedua Amerika Serikat?",
                  "Berapa penduduk Indonesia saat ini?",
                  "Berapa harga emas sekarang?"):
            d = mtva.decide(q)
            self.assertEqual(d["decision"], "ABSTAIN", q)
            self.assertEqual(d["risiko"], "tinggi", q)

    def test_faktual_sedang_tanpa_kartu_abstain(self):
        d = mtva.decide("Siapa penemu radio?")
        self.assertEqual(d["decision"], "ABSTAIN")

    def test_nonfaktual_lolos(self):
        for q in ("Jelaskan fotosintesis dalam 2 kalimat",
                  "Buat rencana belajar Python 7 hari", "Halo"):
            self.assertEqual(mtva.decide(q)["decision"], "ACCEPT", q)

    def test_wiring_chat_kalibrasi(self):
        ans, src = features.generate_chat_answer(
            "17 ditambah 25 berapa?", "fallback")
        self.assertEqual(src, "matematika_deterministik")
        self.assertIn("= 42", ans)
        ans, src = features.generate_chat_answer(
            "Siapa penulis novel karangan itu?", "fallback")
        self.assertEqual(src, "mtva_abstain")


if __name__ == "__main__":
    unittest.main()
