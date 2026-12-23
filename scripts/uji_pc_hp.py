#!/usr/bin/env python3
"""Uji satu perintah di PC/HP nyata (stdlib, tanpa kredensial/biaya).

  python3 scripts/uji_pc_hp.py [--cepat] [--json] [--laporan FILE]

Melaporkan: versi Python/OS/CPU/RAM, ukuran statis mentah+gzip, tes
penuh (kecuali --cepat), health check nyata server lokal di port
bebas 127.0.0.1 dengan state sementara, latensi chat lokal
(median/p95), degradasi jujur (MCP/model besar tanpa konfigurasi).
Tidak menyentuh state pengguna, tidak membuka jaringan keluar.
Hasil di mesin pengembang BUKAN bukti PC i5/HP target — jalankan di
mesin target dan simpan keluarannya (docs/UJI-PC-HP.md).
"""
import argparse
import gzip
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def ram_gb():
    try:
        if hasattr(os, "sysconf"):
            return round(os.sysconf("SC_PHYS_PAGES")
                         * os.sysconf("SC_PAGE_SIZE") / 1e9, 2)
    except (ValueError, OSError):
        pass
    return None


def static_sizes():
    raw = b"".join((ROOT / "webapp/static" / f).read_bytes()
                   for f in ("index.html", "app.css", "app.js"))
    return {"raw_bytes": len(raw), "gzip_bytes": len(gzip.compress(raw, 6)),
            "budget_gzip_bytes": 150_000,
            "pass": len(gzip.compress(raw, 6)) < 150_000}


def run_tests():
    start = time.time()
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
        cwd=ROOT, capture_output=True, text=True, timeout=600)
    tail = (proc.stdout + proc.stderr).strip().splitlines()[-3:]
    return {"pass": proc.returncode == 0,
            "seconds": round(time.time() - start, 2), "tail": tail}


def health_and_latency(rounds=9):
    os.environ["WEBAPP_SCHEDULER"] = "0"
    tmp = tempfile.TemporaryDirectory()
    os.environ["WEBAPP_STATE_FILE"] = str(Path(tmp.name) / "state.json")
    for key in ("RUSA_BIG_MODEL_URL", "RUSA_BIG_MODEL",
                "RUSAAI_VERITY_MCP_URL", "RUSAAI_VERITY_MCP_TOKEN",
                "RUSAAI_STUDIO_MCP_URL", "RUSAAI_STUDIO_MCP_TOKEN"):
        os.environ.pop(key, None)
    from webapp.server import make_server
    server = make_server(port=0)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        def call(path, body=None):
            data = None if body is None else json.dumps(body).encode()
            req = urllib.request.Request(
                "http://127.0.0.1:%d%s" % (port, path), data=data,
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as res:
                return json.loads(res.read().decode())
        t0 = time.time()
        health = call("/api/health")
        health_ms = round((time.time() - t0) * 1000, 1)
        lat = []
        for _ in range(rounds):
            t0 = time.time()
            call("/api/chat", {"message": "cek health komponen"})
            lat.append((time.time() - t0) * 1000)
        lat.sort()
        return {
            "health_ms": health_ms,
            "server_responds": bool(health.get("app_version")),
            "doctor_checks": {c["name"]: c["ok"] for c in
                              ((health.get("rusaai") or {}).get("doctor")
                               or {}).get("checks", [])},
            "remote_ok": health.get("remote_ok"),
            "degradation_honest": (
                ((health.get("deployment") or {}).get("verity_mcp") or {})
                .get("status") not in ("TERHUBUNG", "SEHAT")
                and (health.get("big_model") or {}).get("status")
                == "BLOCKED_NEEDS_BIG_MODEL"),
            "chat_median_ms": round(statistics.median(lat), 1),
            "chat_p95_ms": round(lat[min(len(lat) - 1,
                                         int(len(lat) * 0.95))], 1),
        }
    finally:
        server.shutdown(); server.server_close(); tmp.cleanup()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cepat", action="store_true",
                    help="lewati tes penuh (hanya health/latensi/ukuran)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--laporan", metavar="FILE",
                    help="tulis laporan JSON ke FILE (lokal saja, "
                         "tanpa kirim data keluar)")
    args = ap.parse_args(argv)
    report = {
        "machine": {"python": platform.python_version(),
                    "os": platform.platform(),
                    "cpu": platform.processor() or platform.machine(),
                    "cpu_count": os.cpu_count(), "ram_gb": ram_gb()},
        "static": static_sizes(),
        "tests": ({"pass": None, "note": "dilewati (--cepat)"}
                  if args.cepat else run_tests()),
        "health": health_and_latency(),
        "note": "NOT VERIFIED untuk PC i5/HP target sampai skrip ini "
                "dijalankan di mesin itu",
    }
    ok = (report["static"]["pass"] and report["health"]["server_responds"]
          and report["health"]["degradation_honest"]
          and report["tests"]["pass"] is not False)
    report["pass"] = bool(ok)
    if args.laporan:
        Path(args.laporan).write_text(
            json.dumps(report, indent=1, ensure_ascii=False),
            encoding="utf-8")
        print("Laporan tertulis: %s" % args.laporan)
    if args.json:
        print(json.dumps(report, indent=1, ensure_ascii=False))
    else:
        print("Mesin: Python %(python)s · %(os)s · CPU %(cpu_count)s · "
              "RAM %(ram_gb)s GB" % report["machine"])
        print("Statis: mentah %(raw_bytes)d B · gzip %(gzip_bytes)d B "
              "(anggaran <150000) pass=%(pass)s" % report["static"])
        print("Tes: %s" % report["tests"])
        print("Health/latensi: %s" % report["health"])
        print(report["note"])
        print("HASIL:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
