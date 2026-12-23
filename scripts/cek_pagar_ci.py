#!/usr/bin/env python3
"""Pagar CI PP-01/PP-02 (temuan uji Codelab 24 Des 2026).

25 tes gaya pytest pernah tidak jalan di CI tanpa ada yang sadar:
suite hijau mengukur subset. Pagar ini menggagalkan CI bila:
- jumlah tes ter-discovery di bawah ratchet ci/test_floor.json,
- ada file tests/test_*.py yatim (tidak menyumbang tes ter-discovery
  dan fungsi test_* bebasnya tidak dibungkus loader),
- ada skipTest/skipUnless di file yang tidak ada di allow_skip
  beralasan (skip tanpa ALLOW_SKIP = gagal),
- kelas wiring e2e wajib hilang dari discovery,
- path VPS atau bind publik muncul di kode runtime
  di luar allowlist beralasan.
Mode --clean-boot: boot webapp hermetik (HOME/cwd/state sementara,
env minimal) dan periksa /api/health, meniru cold install.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME_DIRS = ["rusa_ai", "webapp", "verity_mcp", "zero_cost_studio", "scripts"]
SKIP_RE = re.compile(r"skipTest|skipUnless|unittest\.skip")
STATIC_PATTERNS = ["/srv/" + "vps_data", "0.0." + "0.0"]


def load_config(root):
    return json.loads((root / "ci" / "test_floor.json").read_text(encoding="utf-8"))


def discovered_ids(root):
    loader = unittest.defaultTestLoader
    suite = loader.discover(str(root / "tests"))
    ids = []

    def walk(s):
        for item in s:
            if isinstance(item, unittest.TestSuite):
                walk(item)
            else:
                ids.append(item.id())

    walk(suite)
    return ids


def check(root, config=None, ids=None):
    """Kembalikan daftar masalah; kosong berarti pagar lolos."""
    config = config or load_config(root)
    ids = ids if ids is not None else discovered_ids(root)
    problems = []
    if len(ids) < config["min_tests"]:
        problems.append(
            "ratchet: %d tes ter-discovery < minimum %d"
            % (len(ids), config["min_tests"]))
    for path in sorted((root / "tests").glob("test_*.py")):
        stem = path.stem
        direct = any(i.startswith("%s." % stem) for i in ids)
        wrapped = any(stem in i for i in ids)
        if not direct and not wrapped:
            problems.append("file tes yatim: tests/%s.py" % stem)
    allow_skip = {e["file"] for e in config.get("allow_skip", []) if e.get("reason")}
    for path in sorted((root / "tests").glob("test_*.py")):
        rel = "tests/%s" % path.name
        if SKIP_RE.search(path.read_text(encoding="utf-8")) and rel not in allow_skip:
            problems.append("skip tanpa ALLOW_SKIP beralasan: %s" % rel)
    for name in config.get("required_e2e", []):
        if not any(name in i for i in ids):
            problems.append("wiring e2e wajib hilang: %s" % name)
    allow_static = {(e["file"], e["pattern"])
                    for e in config.get("static_scan_allow", []) if e.get("reason")}
    for dirname in RUNTIME_DIRS:
        base = root / dirname
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.py")):
            rel = str(path.relative_to(root))
            text = path.read_text(encoding="utf-8", errors="replace")
            for pattern in STATIC_PATTERNS:
                if pattern in text and (rel, pattern) not in allow_static:
                    problems.append(
                        "static scan: %s memuat %s di luar allowlist" % (rel, pattern))
    return problems


def clean_boot(root, port=18799, timeout=30):
    with tempfile.TemporaryDirectory() as tmp:
        env = {"PATH": os.environ.get("PATH", ""), "HOME": tmp,
               "PYTHONPATH": str(root),
               "WEBAPP_SCHEDULER": "0",
               "WEBAPP_STATE_FILE": str(Path(tmp) / "state.json")}
        proc = subprocess.Popen(
            [sys.executable, "-m", "webapp", "--port", str(port), "--no-browser"],
            cwd=tmp, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        try:
            deadline = time.time() + timeout
            while time.time() < deadline:
                if proc.poll() is not None:
                    out = proc.stdout.read().decode("utf-8", "replace")
                    return "clean-boot: server mati dini: %s" % out[-500:]
                try:
                    with urllib.request.urlopen(
                            "http://127.0.0.1:%d/api/health" % port, timeout=2) as r:
                        health = json.loads(r.read().decode("utf-8"))
                    if not health.get("app_version"):
                        return "clean-boot: health tanpa app_version: %r" % health
                    return None
                except Exception:
                    time.sleep(0.5)
            return "clean-boot: health tidak menjawab dalam %d dtk" % timeout
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--clean-boot", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    problems = check(root)
    if args.clean_boot:
        problem = clean_boot(root)
        if problem:
            problems.append(problem)
    if problems:
        for problem in problems:
            print("PAGAR CI GAGAL:", problem)
        return 1
    print("PAGAR CI OK: ratchet, yatim, skip, e2e, static scan%s lolos"
          % (", clean-boot" if args.clean_boot else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
