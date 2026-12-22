"""Test untuk vps_drive_storage (tanpa Drive/tar asli)."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "vps_drive_storage", Path(__file__).with_name("vps_drive_storage.py")
)
vds = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vds)


class TestRotate(unittest.TestCase):
    def test_keep_terbaru_dipertahankan(self):
        snaps = [Path(f"workspace-2026010{i}.tar.zst") for i in range(1, 6)]
        old = vds.rotate_snapshots(snaps, keep=3)
        self.assertEqual([p.name for p in old], ["workspace-20260101.tar.zst", "workspace-20260102.tar.zst"])

    def test_tidak_ada_yang_dihapus_bila_sedikit(self):
        snaps = [Path("workspace-a.tar.zst")]
        self.assertEqual(vds.rotate_snapshots(snaps, keep=3), [])

    def test_keep_nol_ditolak(self):
        # Regresi bug awal: snaps[:-0] == [] sehingga rotasi tidak jalan.
        with self.assertRaises(ValueError):
            vds.rotate_snapshots([Path("a")], keep=0)


class TestChecksum(unittest.TestCase):
    def test_checksum_cocok_dan_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.bin"
            p.write_bytes(b"halo")
            ok = vds.sha256(p)
            self.assertEqual(vds.verify_checksum(p, ok), ok)
            with self.assertRaises(RuntimeError):
                vds.verify_checksum(p, "0" * 64)


class TestCliDanValidasi(unittest.TestCase):
    def test_perintah_tidak_dikenal_ditolak(self):
        # Regresi bug awal: argumen apa pun selain snapshot memicu restore.
        self.assertEqual(vds.main(["snapshoot"]), 2)
        self.assertEqual(vds.main([]), 2)

    def test_snapshot_sumber_hilang(self):
        with self.assertRaises(FileNotFoundError):
            vds.snapshot(src="/tidak/ada/folder-ini")

    def test_restore_manifest_hilang(self):
        lama = vds.ROOT
        try:
            with tempfile.TemporaryDirectory() as d:
                vds.ROOT = Path(d)
                with self.assertRaises(FileNotFoundError):
                    vds.restore(dest=d)
        finally:
            vds.ROOT = lama

    def test_manifest_atomik(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            vds._write_manifest({"file": "a.tar.zst"}, root=root)
            meta = json.loads((root / "manifest.json").read_text())
            self.assertEqual(meta["file"], "a.tar.zst")
            self.assertFalse((root / "manifest.json.tmp").exists())


if __name__ == "__main__":
    unittest.main()
