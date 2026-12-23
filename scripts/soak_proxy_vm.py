#!/usr/bin/env python3
"""Soak + performa PROXY VM (bukan bukti PC i5/HP target).

Server nyata (subprocess, state sementara, 127.0.0.1, scheduler mati)
diberi beban berulang chat/task/jadwal/template/project, lalu di tengah
jalan backup -> mutasi penanda -> server berhenti -> restore -> server
jalan lagi -> state diverifikasi utuh (penanda hilang, hitungan sama).
Mengukur durasi total, latensi p50/p95 per kategori, RSS awal/puncak
(/proc, Linux; None bila tak tersedia), dan jumlah error.

  python3 scripts/soak_proxy_vm.py [--rounds 60] [--laporan FILE.json]
"""
import argparse
import base64
import json
import os
import platform
import socket
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def percentile(values, pct):
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, -(-len(ordered) * pct // 100))  # ceil
    return round(ordered[min(rank, len(ordered)) - 1], 2)


def rss_mb(pid):
    try:
        for line in Path("/proc/%d/status" % pid).read_text().splitlines():
            if line.startswith("VmRSS:"):
                return round(int(line.split()[1]) / 1024, 2)
    except (OSError, ValueError, IndexError):
        pass
    return None


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Client:
    def __init__(self, port):
        self.base = "http://127.0.0.1:%d" % port
        self.lat = {}
        self.errors = []

    def call(self, category, path, body=None, expect=200):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(
            self.base + path, data=data,
            headers={"Content-Type": "application/json"})
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=20) as res:
                status, payload = res.status, json.loads(res.read().decode())
        except urllib.error.HTTPError as e:
            status = e.code
            try:
                payload = json.loads(e.read().decode())
            except Exception:
                payload = {}
        except Exception as e:  # koneksi putus dsb = error soak
            self.errors.append("%s %s: %r" % (category, path, e))
            return 0, {}
        finally:
            self.lat.setdefault(category, []).append(
                (time.perf_counter() - start) * 1000)
        if status != expect:
            self.errors.append("%s %s -> %s %s" % (
                category, path, status, str(payload)[:200]))
        return status, payload


def start_server(port, state):
    env = dict(os.environ, WEBAPP_SCHEDULER="0",
               WEBAPP_STATE_FILE=str(state))
    for k in list(env):
        if "TOKEN" in k or "API_KEY" in k:
            env.pop(k, None)
    proc = subprocess.Popen(
        [sys.executable, "-m", "webapp", "--port", str(port),
         "--no-browser"], cwd=ROOT, env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.time() + 30
    while time.time() < deadline:
        if proc.poll() is not None:
            raise SystemExit("server berhenti saat start rc=%s" % proc.returncode)
        try:
            with urllib.request.urlopen(
                    "http://127.0.0.1:%d/api/health" % port, timeout=2) as r:
                if r.status == 200:
                    return proc
        except Exception:
            time.sleep(0.2)
    proc.kill()
    raise SystemExit("server tidak sehat dalam 30 dtk")


def counts(client):
    _, w = client.call("cek", "/api/workers")
    _, s = client.call("cek", "/api/schedules")
    _, t = client.call("cek", "/api/templates")
    _, p = client.call("cek", "/api/projects")
    return {"workers": len(w.get("workers", [])),
            "tasks": len(w.get("tasks", [])),
            "schedules": len(s.get("schedules", [])),
            "templates": len(t.get("templates", [])),
            "projects": len(p.get("projects", []))}


def run_rounds(client, worker_id, first, last):
    for i in range(first, last):
        client.call("chat", "/api/chat",
                    {"message": "cek health komponen %d" % i,
                     "mode": "otomatis"})
        _, r = client.call("task", "/api/orchestrator/assign", {
            "worker_id": worker_id, "task": "cek health komponen",
            "timeout_sec": 30, "max_retries": 0,
            "idempotency_key": "soak-%d" % i})
        tid = (r.get("task") or {}).get("id")
        if tid and (r.get("task") or {}).get("state") in (
                "queued", "running", "blocked"):
            client.call("task", "/api/tasks/cancel", {"task_id": tid})
        _, r = client.call("jadwal", "/api/schedules", {
            "name": "Soak %d" % i, "task": "cek health",
            "worker_id": "orchestrator", "start_at": 1893456000,
            "pattern": "harian", "reasoning_level": "lokal",
            "enabled": False})
        sid = (r.get("schedule") or {}).get("id")
        if sid:
            client.call("jadwal", "/api/schedules/delete", {"id": sid})
        _, r = client.call("template", "/api/templates", {
            "name": "Soak %d" % i, "category": "prompt",
            "description": "", "body": "Halo {{nama}}", "fields": {}})
        tid = (r.get("template") or {}).get("id")
        if tid:
            client.call("template", "/api/templates/delete", {"id": tid})
        if i % 10 == 0:
            _, r = client.call("project", "/api/projects",
                               {"name": "SoakProj %d" % i})
            pid = (r.get("project") or {}).get("id")
            if pid:
                client.call("project", "/api/projects/sources", {
                    "project_id": pid, "filename": "catatan.txt",
                    "content_b64": base64.b64encode(
                        ("Fakta soak %d: gudang utara." % i).encode()
                    ).decode()})
                _, c = client.call("project", "/api/projects/chats",
                                   {"project_id": pid, "title": "tanya"})
                cid = (c.get("chat") or {}).get("id")
                if cid:
                    client.call("project", "/api/projects/chat", {
                        "project_id": pid, "chat_id": cid,
                        "message": "di mana gudang?"})
        else:
            client.call("project", "/api/projects")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rounds", type=int, default=60)
    ap.add_argument("--laporan", default="")
    args = ap.parse_args(argv)
    if args.rounds < 4:
        raise SystemExit("--rounds minimal 4")
    tmp = tempfile.TemporaryDirectory()
    state = Path(tmp.name) / "state.json"
    backup = Path(tmp.name) / "backup.json"
    port = free_port()
    client = Client(port)
    started = time.perf_counter()
    proc = start_server(port, state)
    rss_awal = rss_mb(proc.pid)
    rss_puncak = rss_awal
    restore_ok = False
    before = after = None
    try:
        _, w = client.call("cek", "/api/workers")
        worker = next((x for x in w.get("workers", [])
                       if x.get("name") == "Produksi"), None)
        if worker is None:
            raise SystemExit("worker Produksi tidak ditemukan")
        half = args.rounds // 2
        run_rounds(client, worker["id"], 0, half)
        rss_puncak = max(x for x in (rss_puncak, rss_mb(proc.pid)) if x)
        before = counts(client)
        subprocess.run([sys.executable, "scripts/backup_state.py", "backup",
                        "--state", str(state), "--out", str(backup)],
                       cwd=ROOT, check=True, capture_output=True, text=True)
        client.call("cek", "/api/projects", {"name": "PENANDA-HARUS-HILANG"})
        proc.terminate()
        proc.wait(timeout=15)
        subprocess.run([sys.executable, "scripts/backup_state.py", "restore",
                        "--backup", str(backup), "--state", str(state),
                        "--force"], cwd=ROOT, check=True,
                       capture_output=True, text=True)
        proc = start_server(port, state)
        after = counts(client)
        _, p = client.call("cek", "/api/projects")
        marker_gone = all(x.get("name") != "PENANDA-HARUS-HILANG"
                          for x in p.get("projects", []))
        restore_ok = bool(marker_gone and before == after)
        if not restore_ok:
            client.errors.append("restore tidak utuh before=%s after=%s "
                                 "marker_gone=%s" % (before, after, marker_gone))
        run_rounds(client, worker["id"], half, args.rounds)
        rss_puncak = max(x for x in (rss_puncak, rss_mb(proc.pid)) if x)
        client.call("cek", "/api/health")
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
    total_req = sum(len(v) for v in client.lat.values())
    all_lat = [x for v in client.lat.values() for x in v]
    report = {
        "label": "PROXY VM pengembang — BUKAN bukti PC i5/HP target",
        "python": platform.python_version(), "os": platform.platform(),
        "rounds": args.rounds, "total_requests": total_req,
        "duration_sec": round(time.perf_counter() - started, 2),
        "errors": len(client.errors), "error_detail": client.errors[:10],
        "latency_ms": {k: {"n": len(v), "p50": percentile(v, 50),
                           "p95": percentile(v, 95),
                           "max": round(max(v), 2)}
                       for k, v in sorted(client.lat.items())},
        "latency_all_ms": {"p50": percentile(all_lat, 50),
                           "p95": percentile(all_lat, 95),
                           "mean": round(statistics.mean(all_lat), 2)},
        "rss_mb_awal": rss_awal, "rss_mb_puncak": rss_puncak,
        "backup_restore_tengah_jalan": {
            "ok": restore_ok, "counts_sebelum": before,
            "counts_sesudah_restore": after},
        "pass": not client.errors and restore_ok,
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if args.laporan:
        Path(args.laporan).write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
    tmp.cleanup()
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
