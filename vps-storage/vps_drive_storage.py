"""Penyimpanan VPS berbasis folder Drive Project.

Struktur: vps-storage/{workspace,apps,db,backups,manifest.json}
Load saat Colab jalan: mount Drive -> restore snapshot terbaru -> jalankan.
Snapshot: tar.zst, checksum SHA-256, rotasi snapshot lama.

Konfigurasi lewat environment variable (opsional):
  RUSAAI_DRIVE_DIR       root vps-storage (default /content/drive/MyDrive/Project/vps-storage)
  RUSAAI_WORKSPACE_SRC   sumber snapshot default (default /content/workspace)
  RUSAAI_DRIVE_FOLDER_ID id folder Drive, hanya untuk dokumentasi (tidak dipakai kode)
"""
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

# ID folder lama dihardcode di versi awal; sekarang hanya dari env, default kosong.
DRIVE_FOLDER_ID = os.environ.get("RUSAAI_DRIVE_FOLDER_ID", "")
ROOT = Path(os.environ.get("RUSAAI_DRIVE_DIR", "/content/drive/MyDrive/Project/vps-storage"))
DEFAULT_SRC = os.environ.get("RUSAAI_WORKSPACE_SRC", "/content/workspace")
MANIFEST_NAME = "manifest.json"
USAGE = "Pakai: python vps_drive_storage.py snapshot [src] [keep] | restore [dest]"


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def rotate_snapshots(snaps, keep=3):
    """Kembalikan snapshot lama yang harus dihapus, urut nama menaik.

    keep harus >= 1. Tanpa validasi ini, keep=0 membuat snaps[:-0] == []
    sehingga tidak ada rotasi sama sekali (bug versi awal).
    """
    if keep < 1:
        raise ValueError("keep harus >= 1")
    ordered = sorted(snaps)
    if len(ordered) <= keep:
        return []
    return ordered[: len(ordered) - keep]


def verify_checksum(path, expected):
    """Raise RuntimeError bila checksum beda (jangan pakai assert)."""
    actual = sha256(path)
    if actual != expected:
        raise RuntimeError(f"checksum mismatch untuk {path}: {actual} != {expected}")
    return actual


def _write_manifest(meta, root=ROOT):
    """Tulis manifest secara atomik: tulis file tmp lalu replace."""
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / (MANIFEST_NAME + ".tmp")
    tmp.write_text(json.dumps(meta, indent=2))
    tmp.replace(root / MANIFEST_NAME)


def snapshot(src=None, keep=3):
    src_path = Path(src or DEFAULT_SRC)
    if not src_path.is_dir():
        raise FileNotFoundError(f"sumber snapshot tidak ada/bukan folder: {src_path}")
    if keep < 1:
        raise ValueError("keep harus >= 1")
    ROOT.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    out = ROOT / f"workspace-{ts}.tar.zst"
    tmp_out = ROOT / (out.name + ".tmp")
    # Arsip ditulis ke file tmp dulu; gagal di tengah tidak meninggalkan
    # arsip setengah jadi yang terlihat seperti snapshot valid.
    try:
        subprocess.run(
            ["tar", "--zstd", "-cf", str(tmp_out), "-C", str(src_path.parent), src_path.name],
            check=True,
        )
        tmp_out.replace(out)
    except BaseException:
        tmp_out.unlink(missing_ok=True)
        raise
    meta = {"file": out.name, "sha256": sha256(out), "bytes": out.stat().st_size, "ts": ts}
    _write_manifest(meta)
    snaps = sorted(ROOT.glob("workspace-*.tar.zst"))
    for old in rotate_snapshots(snaps, keep=keep):
        old.unlink(missing_ok=True)
    return meta


def restore(dest="/content"):
    manifest_path = ROOT / MANIFEST_NAME
    if not manifest_path.is_file():
        raise FileNotFoundError(f"manifest tidak ditemukan: {manifest_path}")
    meta = json.loads(manifest_path.read_text())
    f = ROOT / meta["file"]
    if not f.is_file():
        raise FileNotFoundError(f"file snapshot tidak ditemukan: {f}")
    if "sha256" in meta:
        verify_checksum(f, meta["sha256"])
    dest_path = Path(dest)
    dest_path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["tar", "--zstd", "-xf", str(f), "-C", str(dest_path)], check=True)
    return meta


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("snapshot", "restore"):
        print(USAGE, file=sys.stderr)
        return 2
    if argv[0] == "snapshot":
        src = argv[1] if len(argv) > 1 else None
        keep = 3
        if len(argv) > 2:
            try:
                keep = int(argv[2])
            except ValueError:
                print("keep harus bilangan bulat", file=sys.stderr)
                return 2
        print(json.dumps(snapshot(src=src, keep=keep), indent=2))
        return 0
    dest = argv[1] if len(argv) > 1 else "/content"
    print(json.dumps(restore(dest=dest), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
