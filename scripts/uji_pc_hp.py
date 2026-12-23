#!/usr/bin/env python3
"""Uji satu perintah di PC/HP nyata (stdlib, tanpa kredensial/biaya).

  python3 scripts/uji_pc_hp.py [--cepat] [--json] [--laporan FILE]

Ambang PASS/FAIL ditetapkan SEBELUM uji (docs/AMBANG-UJI-PC-HP.md),
bukan disesuaikan sesudah hasil terlihat. Laporan menilai tiap butir
PASS / FAIL / NOT_VERIFIED terhadap ambang itu. Butir HP fisik
(reload browser HP, Wi-Fi putus, latensi HP) tidak bisa diukur skrip
ini: statusnya NOT_VERIFIED + checklist terstruktur untuk diisi dari
HP target. Hasil di mesin pengembang/VM adalah PROXY, bukan bukti
PC i5/HP target.

Tidak menyentuh state pengguna (state sementara), tidak membuka
jaringan keluar. Uji token salah membuka bind LAN sesaat (<1 dtk,
port acak, token kuat) hanya untuk membuktikan penolakan 401.
"""
import argparse
import base64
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
import urllib.error
import urllib.request
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Ambang tertulis sebelum uji — dasar tiap angka di docs/AMBANG-UJI-PC-HP.md.
AMBANG = {
    "ram_puncak_mib": 1536,        # <= 1,5 GiB dari RAM 8 GB target
    "swap_delta_mib": 128,         # kenaikan swap/pagefile selama uji
    "chat_p95_ms": 750,            # API/chat lokal di PC target
    "pdf_indeks_detik": 10,        # PDF fixture kecil 3 halaman
    "antrean_detik": 60,           # 6 tugas fixture selesai, tanpa macet
    "restart_detik": 15,           # muat ulang state + tugas utuh
    "hp_chat_p95_ms": 1500,        # checklist HP fisik
    "hp_reload_detik": 5,          # checklist HP fisik
    "hp_pulih_detik": 15,          # checklist HP fisik sesudah Wi-Fi kembali
    "statis_gzip_bytes": 150_000,
}

CHECKLIST_HP = [
    {"butir": "hp_ui_tampil", "ambang": "UI tampil utuh di browser HP",
     "status": "NOT_VERIFIED", "hasil": None},
    {"butir": "hp_chat_p95_ms", "ambang": AMBANG["hp_chat_p95_ms"],
     "satuan": "ms", "status": "NOT_VERIFIED", "hasil": None},
    {"butir": "hp_token_salah", "ambang": "401 tanpa data aplikasi",
     "status": "NOT_VERIFIED", "hasil": None},
    {"butir": "hp_sesi_kedaluwarsa",
     "ambang": "ditolak dan meminta URL bertoken baru",
     "status": "NOT_VERIFIED", "hasil": None},
    {"butir": "hp_reload_detik", "ambang": AMBANG["hp_reload_detik"],
     "satuan": "detik", "status": "NOT_VERIFIED", "hasil": None},
    {"butir": "hp_koneksi_putus",
     "ambang": "gagal jujur saat Wi-Fi mati; pulih <= %d detik sesudah "
               "Wi-Fi kembali tanpa restart PC" % AMBANG["hp_pulih_detik"],
     "status": "NOT_VERIFIED", "hasil": None},
]


def nilai(terukur, ambang):
    """PASS bila terukur <= ambang; NOT_VERIFIED bila tak terukur."""
    if terukur is None:
        return "NOT_VERIFIED"
    return "PASS" if terukur <= ambang else "FAIL"


def nilai_bool(ok):
    if ok is None:
        return "NOT_VERIFIED"
    return "PASS" if ok else "FAIL"


def ram_gb():
    try:
        if hasattr(os, "sysconf"):
            return round(os.sysconf("SC_PHYS_PAGES")
                         * os.sysconf("SC_PAGE_SIZE") / 1e9, 2)
    except (ValueError, OSError):
        pass
    if os.name == "nt":
        try:
            import ctypes

            class _Mem(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong),
                            ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong),
                            ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

            m = _Mem()
            m.dwLength = ctypes.sizeof(_Mem)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                return round(m.ullTotalPhys / 1e9, 2)
        except Exception:
            pass
    return None


def rss_puncak_mib():
    try:
        import resource
        kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        # Linux: KiB; macOS: byte.
        mib = kb / 1024 if sys.platform.startswith("linux") else kb / 1048576
        return round(mib, 1)
    except Exception:
        pass
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            class _Counters(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD),
                            ("PageFaultCount", wintypes.DWORD),
                            ("PeakWorkingSetSize", ctypes.c_size_t),
                            ("WorkingSetSize", ctypes.c_size_t),
                            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t),
                            ("PeakPagefileUsage", ctypes.c_size_t)]

            c = _Counters()
            c.cb = ctypes.sizeof(_Counters)
            psapi = ctypes.windll.psapi
            if psapi.GetProcessMemoryInfo(
                    ctypes.windll.kernel32.GetCurrentProcess(),
                    ctypes.byref(c), c.cb):
                return round(c.PeakWorkingSetSize / 1048576, 1)
        except Exception:
            pass
    return None


def swap_terpakai_mib():
    try:
        info = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            k, _, v = line.partition(":")
            info[k] = int(v.split()[0])  # KiB
        return round((info["SwapTotal"] - info["SwapFree"]) / 1024, 1)
    except Exception:
        return None


def static_sizes():
    raw = b"".join((ROOT / "webapp/static" / f).read_bytes()
                   for f in ("index.html", "app.css", "app.js"))
    gz = len(gzip.compress(raw, 6))
    return {"raw_bytes": len(raw), "gzip_bytes": gz,
            "budget_gzip_bytes": AMBANG["statis_gzip_bytes"],
            "pass": gz < AMBANG["statis_gzip_bytes"]}


def run_tests():
    start = time.time()
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
        cwd=ROOT, capture_output=True, text=True, timeout=600)
    tail = (proc.stdout + proc.stderr).strip().splitlines()[-3:]
    return {"pass": proc.returncode == 0,
            "seconds": round(time.time() - start, 2), "tail": tail}


def _pdf_fixture(pages):
    """PDF fixture kecil berlabel uji (bukan dokumen pengguna)."""
    streams, content_ids, next_id = [], [], 3
    for text in pages:
        esc = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        data = zlib.compress(
            ("BT /F1 12 Tf 72 720 Td (%s) Tj ET" % esc).encode())
        streams.append(b"<< /Length %d /Filter /FlateDecode >>\nstream\n"
                       % len(data) + data + b"\nendstream")
        content_ids.append(next_id)
        next_id += 1
    page_ids = list(range(next_id, next_id + len(pages)))
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               ("<< /Type /Pages /Kids [%s] /Count %d >>"
                % (" ".join("%d 0 R" % i for i in page_ids),
                   len(pages))).encode()]
    objects.extend(streams)
    for cid in content_ids:
        objects.append(("<< /Type /Page /Parent 2 0 R /Contents %d 0 R "
                        "/Resources << /Font << /F1 << /Type /Font "
                        "/Subtype /Type1 /BaseFont /Helvetica >> >> >> >>"
                        % cid).encode())
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for off in offsets:
        out += ("%010d 00000 n \n" % off).encode()
    out += ("trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
            % (len(objects) + 1, xref)).encode()
    return bytes(out)


def _ukur_pdf_antrean_restart(state_file):
    """Indeks PDF fixture, antrean 6 tugas, restart state — state sementara."""
    from webapp import projects, workers
    hasil = {}
    t0 = time.time()
    prj = projects.create_project("Uji ambang (fixture)")
    pid = prj["project"]["id"] if "project" in prj else prj["id"]
    pdf = _pdf_fixture(["halaman satu uji ambang",
                        "halaman dua kata kunci zebrauji",
                        "halaman tiga penutup"])
    up = projects.upload_source(
        pid, "fixture-uji.pdf", base64.b64encode(pdf).decode())
    hasil["pdf_indeks_detik"] = round(time.time() - t0, 2)
    src = up.get("source") or {}
    hasil["pdf_terindeks"] = bool(
        src.get("page_count") == 3
        and str(src.get("status", "")).startswith("terindeks"))
    # Antrean worker: 6 tugas fixture diproses sampai selesai/macet.
    w = workers.create_worker("UjiAmbang", "qc", "fixture uji ambang")
    wid = w["worker"]["id"] if "worker" in w else w["id"]
    t0 = time.time()
    ids = []
    for i in range(6):
        t = workers.assign_task(wid, "tugas fixture %d" % i,
                                idempotency_key="uji-ambang-%d" % i)
        ids.append(t["task"]["id"] if "task" in t else t["id"])
    selesai = 0
    for tid in ids:
        try:
            r = workers.process_task(tid, lambda text: {"answer": "selesai: " + text, "meta": {"tier": "T0", "verdict": "DIIZINKAN", "rule_id": "uji-ambang", "jalur": "lokal"}})
            status = (r.get("task") or r).get("status")
        except Exception:
            status = None
        if status in ("review", "menunggu_qc", "completed", "selesai"):
            selesai += 1
    hasil["antrean_detik"] = round(time.time() - t0, 2)
    hasil["antrean_selesai"] = "%d/6" % selesai
    hasil["antrean_tuntas"] = selesai == 6
    # Restart: muat ulang state dari disk, tugas harus utuh.
    t0 = time.time()
    state = json.loads(Path(state_file).read_text(encoding="utf-8"))
    teks = json.dumps(state)
    hasil["restart_detik"] = round(time.time() - t0, 2)
    hasil["restart_utuh"] = all(tid in teks for tid in ids)
    return hasil


def _ukur_token_salah():
    """Bind LAN sesaat port acak: tanpa/salah token harus 401."""
    from webapp.server import make_server
    token = "uji-ambang-token-kuat-0123456789"
    server = make_server(port=0, host="0.0.0.0", lan_token=token)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        def status(headers=None):
            req = urllib.request.Request(
                "http://127.0.0.1:%d/api/health" % port,
                headers=headers or {})
            try:
                with urllib.request.urlopen(req, timeout=5) as res:
                    return res.status
            except urllib.error.HTTPError as e:
                return e.code
        return {"tanpa_token": status(),
                "token_salah": status({"X-RusaAi-Token": "salah-total"}),
                "token_benar": status({"X-RusaAi-Token": token})}
    finally:
        server.shutdown(); server.server_close()


def health_and_latency(rounds=21):
    os.environ["WEBAPP_SCHEDULER"] = "0"
    tmp = tempfile.TemporaryDirectory()
    state_file = str(Path(tmp.name) / "state.json")
    os.environ["WEBAPP_STATE_FILE"] = state_file
    for key in ("RUSA_BIG_MODEL_URL", "RUSA_BIG_MODEL",
                "RUSAAI_VERITY_MCP_URL", "RUSAAI_VERITY_MCP_TOKEN",
                "RUSAAI_STUDIO_MCP_URL", "RUSAAI_STUDIO_MCP_TOKEN"):
        os.environ.pop(key, None)
    swap_awal = swap_terpakai_mib()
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
        p95 = lat[min(len(lat) - 1, int(len(lat) * 0.95))]
        ukur = _ukur_pdf_antrean_restart(state_file)
        token = _ukur_token_salah()
        swap_akhir = swap_terpakai_mib()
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
            "chat_p95_ms": round(p95, 1),
            "chat_sampel": len(lat),
            "ram_puncak_mib": rss_puncak_mib(),
            "swap_delta_mib": (None if swap_awal is None or swap_akhir is None
                               else round(max(0.0, swap_akhir - swap_awal), 1)),
            "token": token,
            **ukur,
        }
    finally:
        server.shutdown(); server.server_close(); tmp.cleanup()


def penilaian(report):
    """Nilai tiap butir terhadap AMBANG; vonis jujur per cakupan."""
    h = report["health"]
    butir = {
        "statis_gzip": nilai(report["static"]["gzip_bytes"],
                             AMBANG["statis_gzip_bytes"]),
        "tes_penuh": nilai_bool(report["tests"]["pass"]),
        "server_merespons": nilai_bool(h["server_responds"]),
        "degradasi_jujur": nilai_bool(h["degradation_honest"]),
        "chat_p95_ms": nilai(h["chat_p95_ms"], AMBANG["chat_p95_ms"]),
        "ram_puncak_mib": nilai(h["ram_puncak_mib"],
                                AMBANG["ram_puncak_mib"]),
        "swap_delta_mib": nilai(h["swap_delta_mib"],
                                AMBANG["swap_delta_mib"]),
        "pdf_indeks_detik": nilai(
            h["pdf_indeks_detik"] if h.get("pdf_terindeks") else None,
            AMBANG["pdf_indeks_detik"]) if h.get("pdf_terindeks") else "FAIL",
        "antrean": (nilai(h["antrean_detik"], AMBANG["antrean_detik"])
                    if h.get("antrean_tuntas") else "FAIL"),
        "restart": (nilai(h["restart_detik"], AMBANG["restart_detik"])
                    if h.get("restart_utuh") else "FAIL"),
        "token_salah_ditolak": nilai_bool(
            h["token"]["tanpa_token"] == 401
            and h["token"]["token_salah"] == 401
            and h["token"]["token_benar"] == 200),
    }
    if "FAIL" in butir.values():
        vonis = "FAIL"
    elif "NOT_VERIFIED" in butir.values():
        vonis = "NOT_VERIFIED"
    else:
        vonis = "PASS"
    return butir, vonis


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cepat", action="store_true",
                    help="lewati tes penuh (vonis bukan uji target lengkap)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--laporan", metavar="FILE",
                    help="tulis laporan JSON ke FILE (lokal saja)")
    args = ap.parse_args(argv)
    report = {
        "machine": {"python": platform.python_version(),
                    "os": platform.platform(),
                    "cpu": platform.processor() or platform.machine(),
                    "cpu_count": os.cpu_count(), "ram_gb": ram_gb()},
        "ambang": AMBANG,
        "static": static_sizes(),
        "tests": ({"pass": None, "note": "dilewati (--cepat)"}
                  if args.cepat else run_tests()),
        "health": health_and_latency(),
        "checklist_hp_fisik": CHECKLIST_HP,
        "note": "NOT VERIFIED untuk PC i5/HP target sampai skrip ini "
                "dijalankan di mesin itu dan checklist HP fisik diisi",
    }
    butir, vonis = penilaian(report)
    report["penilaian"] = butir
    report["vonis_otomatis"] = vonis
    report["pass"] = vonis == "PASS"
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
        for nama, status in butir.items():
            print("  %-22s %s" % (nama, status))
        print("Checklist HP fisik: NOT_VERIFIED (isi LAPORAN-HASIL-UJI.txt "
              "dari HP target)")
        print(report["note"])
        print("HASIL:", vonis)
    return 0 if vonis == "PASS" else 1 if vonis == "FAIL" else 2


if __name__ == "__main__":
    raise SystemExit(main())
