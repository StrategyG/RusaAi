# Tes modul Gemini Neon + tes penantang Muse. Fixture Muse, bukan bukti mesin target.


import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from webapp import cross_process_lock as lock_mod
from webapp.cross_process_lock import CrossProcessFileLock, FileLockTimeout


class TestCrossProcessFileLock(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.base = Path(self.tmpdir.name)

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def _write_lock(self, path: Path, pid: int, timestamp: float, token: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"pid": pid, "timestamp": timestamp, "token": token}),
            encoding="utf-8",
        )

    def test_two_objects_timeout_not_deadlock(self) -> None:
        lock_file = self.base / "app.lock"
        lock_a = CrossProcessFileLock(lock_file, timeout=0.5, stale_after=30.0)
        lock_b = CrossProcessFileLock(lock_file, timeout=0.12, stale_after=30.0)

        lock_a.acquire()
        try:
            start = time.monotonic()
            with self.assertRaises(FileLockTimeout):
                lock_b.acquire()
            elapsed = time.monotonic() - start
            self.assertGreaterEqual(elapsed, 0.1)
            self.assertLess(elapsed, 1.0)
            self.assertTrue(lock_file.exists())
        finally:
            lock_a.release()

        self.assertFalse(lock_file.exists())

    def test_stale_lock_dead_pid_is_taken_over(self) -> None:
        lock_file = self.base / "stale_dead.lock"
        self._write_lock(lock_file, pid=999999, timestamp=time.time() - 45.0, token="old-tok")

        lock = CrossProcessFileLock(lock_file, timeout=0.5, stale_after=30.0)
        with mock.patch.object(lock_mod, "is_pid_alive", return_value=False):
            with lock:
                data = json.loads(lock_file.read_text(encoding="utf-8"))
                self.assertEqual(data["pid"], os.getpid())
                self.assertNotEqual(data["token"], "old-tok")

        self.assertFalse(lock_file.exists())

    def test_fresh_lock_alive_pid_not_taken_over(self) -> None:
        lock_file = self.base / "fresh_alive.lock"
        self._write_lock(lock_file, pid=os.getpid(), timestamp=time.time(), token="alive-tok")

        lock = CrossProcessFileLock(lock_file, timeout=0.1, stale_after=30.0)
        with self.assertRaises(FileLockTimeout):
            lock.acquire()

        data = json.loads(lock_file.read_text(encoding="utf-8"))
        self.assertEqual(data["token"], "alive-tok")

    def test_stale_alive_pid_only_taken_over_after_4x_stale_after(self) -> None:
        lock_file = self.base / "stale_4x.lock"
        self._write_lock(lock_file, pid=os.getpid(), timestamp=time.time() - 60.0, token="mid-tok")

        lock_mid = CrossProcessFileLock(lock_file, timeout=0.08, stale_after=30.0)
        with self.assertRaises(FileLockTimeout):
            lock_mid.acquire()

        self._write_lock(lock_file, pid=os.getpid(), timestamp=time.time() - 130.0, token="ancient-tok")
        lock_old = CrossProcessFileLock(lock_file, timeout=0.5, stale_after=30.0)
        with lock_old:
            data = json.loads(lock_file.read_text(encoding="utf-8"))
            self.assertNotEqual(data["token"], "ancient-tok")

    def test_release_twice_and_without_acquire_are_idempotent(self) -> None:
        lock_file = self.base / "idempotent.lock"
        lock = CrossProcessFileLock(lock_file, timeout=0.5)
        lock.release()  # tanpa acquire

        lock.acquire()
        self.assertTrue(lock_file.exists())
        lock.release()
        self.assertFalse(lock_file.exists())
        lock.release()  # release kedua kali

    def test_context_manager_releases_lock_and_propagates_exception(self) -> None:
        lock_file = self.base / "exc.lock"
        with self.assertRaisesRegex(ValueError, "kesalahan uji"):
            with CrossProcessFileLock(lock_file, timeout=0.5):
                self.assertTrue(lock_file.exists())
                raise ValueError("kesalahan uji")

        self.assertFalse(lock_file.exists())

    def test_creates_missing_parent_directories(self) -> None:
        lock_file = self.base / "nested" / "sub" / "worker.lock"
        self.assertFalse(lock_file.parent.exists())

        with CrossProcessFileLock(lock_file, timeout=0.5):
            self.assertTrue(lock_file.exists())

        self.assertTrue(lock_file.parent.exists())
        self.assertFalse(lock_file.exists())

    def test_release_does_not_delete_if_token_replaced_by_other(self) -> None:
        lock_file = self.base / "hijacked.lock"
        lock = CrossProcessFileLock(lock_file, timeout=0.5)
        lock.acquire()

        self._write_lock(lock_file, pid=12345, timestamp=time.time(), token="pihak-lain")
        lock.release()

        self.assertTrue(lock_file.exists())
        data = json.loads(lock_file.read_text(encoding="utf-8"))
        self.assertEqual(data["token"], "pihak-lain")




import unittest

from webapp.claim_support import (
    MAX_TEXT_CHARS,
    THRESHOLD_SUPPORTED,
    score_claim_support,
)


class TestScoreClaimSupport(unittest.TestCase):
    def test_paraphrase_supported(self) -> None:
        claim = "Biaya pengiriman produk perusahaan naik 2,5% menjadi Rp1.500.000 per bulan."
        page = (
            "Laporan bulannya menunjukkan biaya pengirimannya untuk produk perusahaannya "
            "naik 2.5 persen hingga 1500000 rupiah."
        )
        res = score_claim_support(claim, page)
        self.assertEqual(res["verdict"], "didukung")
        self.assertGreaterEqual(res["score"], THRESHOLD_SUPPORTED)
        self.assertEqual(res["numbers_missing"], [])
        self.assertIn("pengirim", res["matched_terms"])
        self.assertIn("biaya", res["matched_terms"])

    def test_changed_fact_one_number_caps_at_lemah(self) -> None:
        claim = "Biaya pengiriman produk mencapai Rp1.500.000 dengan diskon 2,5%."
        page = "Biaya pengiriman produk mencapai Rp2.000.000 dengan diskon 2,5%."
        res = score_claim_support(claim, page)
        self.assertEqual(res["verdict"], "lemah")
        self.assertEqual(len(res["numbers_missing"]), 1)
        self.assertLess(res["score"], THRESHOLD_SUPPORTED)

    def test_changed_fact_two_numbers_is_tidak_didukung(self) -> None:
        claim = "Biaya pengiriman produk mencapai Rp1.500.000 dengan diskon 2,5%."
        page = "Biaya pengiriman produk mencapai Rp2.000.000 dengan diskon 5%."
        res = score_claim_support(claim, page)
        self.assertEqual(res["verdict"], "tidak_didukung")
        self.assertEqual(len(res["numbers_missing"]), 2)

    def test_empty_claim(self) -> None:
        res = score_claim_support("   ", "Dokumen ini memuat laporan keuangan.")
        self.assertEqual(res["verdict"], "tidak_didukung")
        self.assertEqual(res["score"], 0.0)
        self.assertEqual(res["matched_terms"], [])
        self.assertEqual(res["numbers_in_claim"], [])

    def test_empty_page(self) -> None:
        res = score_claim_support("Omzet mencapai Rp1.500.000.", "")
        self.assertEqual(res["verdict"], "tidak_didukung")
        self.assertEqual(res["score"], 0.0)
        self.assertEqual(res["matched_terms"], [])
        self.assertEqual(len(res["numbers_missing"]), 1)

    def test_currency_indonesian_thousands_equivalence(self) -> None:
        res = score_claim_support("Tagihan bernilai Rp1.500.000.", "Total tagihan adalah 1500000.")
        self.assertEqual(res["numbers_missing"], [])
        self.assertEqual(res["verdict"], "didukung")

        res_thousand = score_claim_support("Jumlah unit 1.500.", "Tercatat 1500 unit tersedia.")
        self.assertEqual(res_thousand["numbers_missing"], [])

    def test_percentage_comma_dot_and_persen_equivalence(self) -> None:
        res_sym = score_claim_support("Bunga pinjaman 2,5%.", "Bunga pinjaman ditetapkan 2.5%.")
        self.assertEqual(res_sym["numbers_missing"], [])
        self.assertEqual(res_sym["verdict"], "didukung")

        res_word = score_claim_support("Bunga pinjaman 2,5%.", "Bunga pinjaman ditetapkan 2.5 persen.")
        self.assertEqual(res_word["numbers_missing"], [])
        self.assertEqual(res_word["verdict"], "didukung")

    def test_long_claim_and_max_chars_cap(self) -> None:
        claim = (
            "Perusahaan mencatat pertumbuhan penjualan tahunan sebesar 12,5% dengan "
            "biaya operasional Rp1.500.000 serta target efisiensi distribusi logistik nasional."
        )
        filler = "kata acak tambahan " * 12000  # > 200.000 karakter
        page = (
            "Pertumbuhan penjualannya tahunan 12.5 persen, biaya operasional 1500000, "
            "dan efisiensi distribusi logistik nasional tercapai. "
            + filler
        )
        self.assertGreater(len(page), MAX_TEXT_CHARS)
        res = score_claim_support(claim, page)
        self.assertEqual(res["verdict"], "didukung")
        self.assertEqual(res["numbers_missing"], [])




import base64
import unittest

from webapp.lan_token_manager import LanTokenManager


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class TestLanTokenManager(unittest.TestCase):
    def test_issue_verify_entropy_and_ttl_expiry(self) -> None:
        clock = FakeClock()
        mgr = LanTokenManager(ttl_seconds=120, grace_seconds=30, clock=clock)

        tok = mgr.issue()
        padding = "=" * (-len(tok) % 4)
        self.assertGreaterEqual(len(base64.urlsafe_b64decode(tok + padding)), 32)
        self.assertTrue(mgr.verify(tok))
        self.assertEqual(mgr.seconds_until_expiry(), 120.0)

        clock.advance(119.5)
        self.assertTrue(mgr.verify(tok))
        self.assertAlmostEqual(mgr.seconds_until_expiry(), 0.5)

        clock.advance(0.5)
        self.assertFalse(mgr.verify(tok))
        self.assertEqual(mgr.seconds_until_expiry(), 0.0)

    def test_rotate_keeps_old_token_during_grace_period(self) -> None:
        clock = FakeClock()
        mgr = LanTokenManager(ttl_seconds=1000, grace_seconds=60, clock=clock)

        t1 = mgr.issue()
        clock.advance(100)
        t2 = mgr.rotate()

        self.assertNotEqual(t1, t2)
        self.assertTrue(mgr.verify(t1))
        self.assertTrue(mgr.verify(t2))
        self.assertEqual(mgr.seconds_until_expiry(t1), 60.0)
        self.assertEqual(mgr.seconds_until_expiry(t2), 1000.0)

        clock.advance(59)
        self.assertTrue(mgr.verify(t1))
        self.assertTrue(mgr.verify(t2))

        clock.advance(1)
        self.assertFalse(mgr.verify(t1))
        self.assertTrue(mgr.verify(t2))

    def test_rotate_caps_old_grace_at_original_ttl(self) -> None:
        clock = FakeClock()
        mgr = LanTokenManager(ttl_seconds=100, grace_seconds=60, clock=clock)

        t1 = mgr.issue()
        clock.advance(85)  # sisa TTL t1 tinggal 15 detik
        t2 = mgr.rotate()

        self.assertEqual(mgr.seconds_until_expiry(t1), 15.0)
        clock.advance(15)
        self.assertFalse(mgr.verify(t1))
        self.assertTrue(mgr.verify(t2))

    def test_max_two_valid_tokens_after_consecutive_rotations(self) -> None:
        clock = FakeClock()
        mgr = LanTokenManager(ttl_seconds=1000, grace_seconds=300, clock=clock)

        t1 = mgr.issue()
        clock.advance(10)
        t2 = mgr.rotate()
        clock.advance(10)
        t3 = mgr.rotate()

        self.assertFalse(mgr.verify(t1))
        self.assertTrue(mgr.verify(t2))
        self.assertTrue(mgr.verify(t3))

    def test_revoke_all_invalidates_primary_and_grace(self) -> None:
        clock = FakeClock()
        mgr = LanTokenManager(ttl_seconds=1000, grace_seconds=300, clock=clock)

        t1 = mgr.issue()
        t2 = mgr.rotate()
        mgr.revoke_all()

        self.assertFalse(mgr.verify(t1))
        self.assertFalse(mgr.verify(t2))
        self.assertEqual(mgr.seconds_until_expiry(), 0.0)

    def test_verify_empty_wrong_type_and_non_ascii_returns_false_without_raise(self) -> None:
        clock = FakeClock()
        mgr = LanTokenManager(clock=clock)
        mgr.issue()

        for bad_input in ("", None, 12345, b"bytes-token", ["list"], {"a": 1}, "tokén🔑"):
            self.assertFalse(mgr.verify(bad_input))




import unittest

from webapp.text_attachment import MAX_BYTES, analyze_text_attachment


class TestAnalyzeTextAttachment(unittest.TestCase):
    def test_utf8_emoji_and_safe_multibyte_truncation(self) -> None:
        # 'a' + keluarga ZWJ (7 code point) + bendera ID (2 code point)
        text = "a👨‍👩‍👧‍👦🇮🇩"
        res = analyze_text_attachment("catatan.bin", text.encode("utf-8"), max_chars=2)
        self.assertTrue(res["ok"])
        self.assertEqual(res["kind"], "teks")
        self.assertEqual(res["encoding"], "utf-8")
        self.assertTrue(res["truncated"])
        self.assertEqual(res["preview"], "a")  # tidak membelah emoji ZWJ

        res_flag = analyze_text_attachment("bendera.dat", "🇮🇩🇮🇩".encode("utf-8"), max_chars=3)
        self.assertTrue(res_flag["truncated"])
        self.assertEqual(res_flag["preview"], "🇮🇩")  # tidak membelah regional indicator

    def test_binary_disguised_as_txt_rejected(self) -> None:
        png_like = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        res = analyze_text_attachment("dokumen.txt", png_like)
        self.assertFalse(res["ok"])
        self.assertEqual(res["kind"], "tidak_didukung")
        self.assertIsNotNone(res["error"])

        high_ctrl = bytes([1, 2, 3, 4, 5] * 20)
        res_ctrl = analyze_text_attachment("log.txt", high_ctrl)
        self.assertFalse(res_ctrl["ok"])
        self.assertEqual(res_ctrl["kind"], "tidak_didukung")

    def test_utf8_bom_and_cp1252_fallback_warning(self) -> None:
        bom_data = b"\xef\xbb\xbf# Judul Dokumen\n\nIsi **penting**."
        res_bom = analyze_text_attachment("tanpa_ekstensi", bom_data)
        self.assertTrue(res_bom["ok"])
        self.assertEqual(res_bom["kind"], "markdown")
        self.assertEqual(res_bom["encoding"], "utf-8-sig")
        self.assertFalse(res_bom["preview"].startswith("\ufeff"))

        cp_data = "Harga €100 — diskon".encode("cp1252")
        res_cp = analyze_text_attachment("nota.txt", cp_data)
        self.assertTrue(res_cp["ok"])
        self.assertEqual(res_cp["encoding"], "cp1252")
        self.assertTrue(any("cp1252" in w for w in res_cp["warnings"]))

    def test_csv_with_quotes_commas_and_newlines(self) -> None:
        csv_text = (
            'nama,alamat,catatan\n'
            '"Budi Santoso","Jl. Merdeka, No. 10","Kutip ""ganda"""\n'
            '"Siti Aminah","Bandung, Jabar","Baris 1\nBaris 2"\n'
        )
        res = analyze_text_attachment("data.txt", csv_text.encode("utf-8"))
        self.assertTrue(res["ok"])
        self.assertEqual(res["kind"], "csv")
        self.assertTrue(any("3 baris, 3 kolom" in w for w in res["warnings"]))

    def test_json_valid_and_broken_with_position(self) -> None:
        valid = b'{"aplikasi": "RusaAi", "worker": 3}'
        res_ok = analyze_text_attachment("konfig.txt", valid)
        self.assertTrue(res_ok["ok"])
        self.assertEqual(res_ok["kind"], "json")
        self.assertIsNone(res_ok["error"])

        broken = b'{\n  "aplikasi": "RusaAi",\n  "worker": \n}'
        res_err = analyze_text_attachment("konfig.txt", broken)
        self.assertFalse(res_err["ok"])
        self.assertEqual(res_err["kind"], "json")
        self.assertIn("baris", res_err["error"])
        self.assertIn("kolom", res_err["error"])
        self.assertIn("posisi", res_err["error"])

    def test_empty_oversize_and_truncated(self) -> None:
        res_empty = analyze_text_attachment("kosong.txt", b"")
        self.assertFalse(res_empty["ok"])
        self.assertEqual(res_empty["kind"], "tidak_didukung")

        res_big = analyze_text_attachment("besar.txt", b"a" * (MAX_BYTES + 1))
        self.assertFalse(res_big["ok"])
        self.assertEqual(res_big["kind"], "tidak_didukung")

        res_trunc = analyze_text_attachment("panjang.txt", ("halo " * 100).encode("utf-8"), max_chars=20)
        self.assertTrue(res_trunc["ok"])
        self.assertTrue(res_trunc["truncated"])
        self.assertEqual(res_trunc["char_count"], 500)
        self.assertEqual(len(res_trunc["preview"]), 20)



import json, multiprocessing as mp, os, tempfile, time, unittest
from pathlib import Path
from webapp.cross_process_lock import CrossProcessFileLock, FileLockTimeout
from webapp.claim_support import score_claim_support
from webapp.lan_token_manager import LanTokenManager
from webapp.text_attachment import analyze_text_attachment

def _writer(lock_path, counter_path, n):
    for _ in range(n):
        with CrossProcessFileLock(lock_path, timeout=20):
            v = int(Path(counter_path).read_text() or "0")
            Path(counter_path).write_text(str(v + 1))

class Penantang(unittest.TestCase):
    def test_t1_multiproses_30_penulis(self):
        with tempfile.TemporaryDirectory() as d:
            lock, counter = f"{d}/x.lock", f"{d}/c.txt"
            Path(counter).write_text("0")
            ps = [mp.Process(target=_writer, args=(lock, counter, 10)) for _ in range(3)]
            [p.start() for p in ps]; [p.join(30) for p in ps]
            self.assertTrue(all(p.exitcode == 0 for p in ps), [p.exitcode for p in ps])
            self.assertEqual(Path(counter).read_text(), "30")
    def test_t1_timeout_dan_token(self):
        with tempfile.TemporaryDirectory() as d:
            p = f"{d}/sub/x.lock"
            a = CrossProcessFileLock(p, timeout=0.2); a.acquire()
            with self.assertRaises(FileLockTimeout):
                CrossProcessFileLock(p, timeout=0.2).acquire()
            # ganti isi file, release a tidak boleh menghapus milik lain
            Path(p).write_text(json.dumps({"pid": os.getpid(), "timestamp": time.time(), "token": "lain"}))
            a.release(); self.assertTrue(Path(p).exists())
            a.release()
    def test_t2_fixture_claude(self):
        page = "Anggaran pelatihan guru sebesar Rp2.500.000 untuk 40 peserta di Bandung pada Maret."
        self.assertEqual(score_claim_support("Pelatihan guru di Bandung diikuti 40 peserta dengan anggaran 2500000 rupiah.", page)["verdict"], "didukung")
        r = score_claim_support("Pelatihan guru di Jakarta diikuti 90 peserta dengan anggaran Rp9.000.000.", page)
        self.assertEqual(r["verdict"], "tidak_didukung", r)
        self.assertEqual(score_claim_support("", page)["score"], 0.0)
        self.assertEqual(score_claim_support("yang dan di", page)["verdict"], "tidak_didukung")
        self.assertEqual(score_claim_support("Kenaikan 2,5% tercatat.", "Kenaikan 2.5% tercatat.")["numbers_missing"], [])
        r = score_claim_support("Biaya 100 dan 200 naik.", "Biaya naik tanpa angka.")
        self.assertEqual(r["verdict"], "tidak_didukung", r)
    def test_t3_jam_suntik(self):
        t = [0.0]; m = LanTokenManager(ttl_seconds=100, grace_seconds=10, clock=lambda: t[0])
        a = m.issue(); self.assertTrue(m.verify(a)); self.assertFalse(m.verify(None)); self.assertFalse(m.verify(""))
        t[0] = 90; b = m.rotate(); self.assertTrue(m.verify(a))
        t[0] = 101; self.assertFalse(m.verify(a)); self.assertTrue(m.verify(b))
        c = m.rotate(); d = m.rotate(); self.assertFalse(m.verify(b)); self.assertTrue(m.verify(c)); self.assertTrue(m.verify(d))
        m.revoke_all(); self.assertFalse(m.verify(d)); self.assertEqual(m.seconds_until_expiry(), 0)
        self.assertNotEqual(m.issue(), m.issue())
    def test_t4_fixture_claude(self):
        self.assertTrue(analyze_text_attachment("a.txt", "halo é😀".encode())["ok"])
        self.assertFalse(analyze_text_attachment("a.txt", b"\x00\x01\x02bin")["ok"])
        r = analyze_text_attachment("a.txt", b"\xef\xbb\xbfhalo"); self.assertEqual(r["preview"], "halo"); self.assertIn("utf-8", r["encoding"])
        r = analyze_text_attachment("a.csv", b'nama,kota\n"a,b",Bandung\nc,Jakarta\n'); self.assertEqual(r["kind"], "csv", r)
        r = analyze_text_attachment("a.json", b'{"a": }'); self.assertFalse(r["ok"]); self.assertTrue(r["error"])
        self.assertEqual(analyze_text_attachment("a.json", b'{"a":1}')["kind"], "json")
        self.assertFalse(analyze_text_attachment("a.txt", b"")["ok"])
        self.assertFalse(analyze_text_attachment("a.txt", b"x" * (2*1024*1024+1))["ok"])
        r = analyze_text_attachment("a.txt", "abcdef".encode(), max_chars=3); self.assertTrue(r["truncated"]); self.assertEqual(r["preview"], "abc")


