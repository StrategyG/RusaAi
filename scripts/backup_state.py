#!/usr/bin/env python3
"""Backup + restore state lokal RusaAi dengan verifikasi SHA-256.

  python3 scripts/backup_state.py backup  [--state FILE] [--out FILE]
  python3 scripts/backup_state.py restore --backup FILE [--state FILE] [--force]

Backup = salinan state JSON + file .sha256 pendamping. Restore menolak
menimpa state yang ada tanpa --force, memverifikasi hash dulu, dan
memvalidasi JSON sebelum menulis (tulis atomik via file sementara).
Tanpa kredensial, tanpa jaringan. State bawaan: env WEBAPP_STATE_FILE
atau ~/.rusaai-webapp/state.json (sama dengan webapp/features.py).
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path


def default_state():
    raw = os.environ.get("WEBAPP_STATE_FILE", "").strip()
    return Path(raw) if raw else Path.home() / ".rusaai-webapp" / "state.json"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def backup(state, out):
    state, out = Path(state), Path(out)
    if not state.is_file():
        raise SystemExit("state tidak ditemukan: %s" % state)
    json.loads(state.read_text(encoding="utf-8"))  # validasi sebelum salin
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(state, out)
    digest = sha256(out)
    Path(str(out) + ".sha256").write_text(
        "%s  %s\n" % (digest, out.name), encoding="utf-8")
    print("BACKUP OK %s sha256=%s" % (out, digest))
    return digest


def restore(backup_file, state, force=False):
    backup_file, state = Path(backup_file), Path(state)
    if not backup_file.is_file():
        raise SystemExit("backup tidak ditemukan: %s" % backup_file)
    sidecar = Path(str(backup_file) + ".sha256")
    if not sidecar.is_file():
        raise SystemExit("sidecar .sha256 tidak ada; restore ditolak "
                         "(hash tidak bisa diverifikasi)")
    if True:
        expected = sidecar.read_text(encoding="utf-8").split()[0]
        actual = sha256(backup_file)
        if actual != expected:
            raise SystemExit("SHA-256 backup TIDAK cocok; restore ditolak")
    data = json.loads(backup_file.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit("backup bukan objek JSON state; restore ditolak")
    if state.is_file() and not force:
        raise SystemExit("state tujuan sudah ada; pakai --force untuk menimpa "
                         "(backup dulu state sekarang)")
    state.parent.mkdir(parents=True, exist_ok=True)
    tmp = state.with_suffix(".restore-tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    tmp.replace(state)
    print("RESTORE OK %s sha256=%s" % (state, sha256(state)))
    return state


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("backup")
    b.add_argument("--state", default=None)
    b.add_argument("--out", default=None)
    r = sub.add_parser("restore")
    r.add_argument("--backup", required=True)
    r.add_argument("--state", default=None)
    r.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    state = Path(args.state) if args.state else default_state()
    if args.cmd == "backup":
        out = Path(args.out) if args.out else Path(
            "rusaai-state-backup-%s.json"
            % time.strftime("%Y%m%d-%H%M%S"))
        backup(state, out)
    else:
        restore(args.backup, state, force=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
