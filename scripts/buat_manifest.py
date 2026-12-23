#!/usr/bin/env python3
"""Buat ulang MANIFEST.sha256 dari daftar file yang sudah terkurasi.

  python3 scripts/buat_manifest.py [--tambah path/relatif ...]

Hash dihitung ulang untuk setiap entri lama (file hilang = gagal
keras, bukan diam-diam dibuang) dan entri --tambah disisipkan
terurut. Jalankan sesudah mengubah file yang termanifest, lalu
verifikasi lewat GET /api/manifest (harus ok:true).
"""
import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "MANIFEST.sha256"


def entries():
    paths = []
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            raise SystemExit("baris manifest rusak: %r" % line)
        paths.append(parts[1].lstrip("*").strip())
    return paths


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tambah", action="append", default=[],
                        help="path relatif file baru untuk dimanifest")
    args = parser.parse_args(argv)
    paths = sorted(set(entries()) | set(args.tambah))
    lines = []
    for rel in paths:
        target = ROOT / rel
        if not target.is_file():
            raise SystemExit("file termanifest hilang: %s" % rel)
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        lines.append("%s  %s" % (digest, rel))
    MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("MANIFEST OK %d entri" % len(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
