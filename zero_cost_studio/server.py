"""Zero-Cost Studio MCP server (inti, stdio, JSON-RPC, stdlib saja).

Tanpa dependensi eksternal dan tanpa panggilan API berbayar.
Transport: newline-delimited JSON-RPC 2.0 di stdin/stdout (stdio MCP).
Tools hanya memutuskan/memeriksa; tidak ada eksekusi berbahaya.
"""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rusa_ai.routing import AutonomousRouter, evaluate_security
from rusa_ai.policy import PolicyEngine, is_secret_path

SERVER_INFO = {"name": "zero-cost-studio", "version": "0.3.0"}
PROTOCOL = "2024-11-05"

TOOLS = [
    {"name": "studio_health", "description": "Status server studio, selalu cost 0", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "routing_decide", "description": "Keputusan routing T0-T4 untuk task/tool", "inputSchema": {"type": "object", "properties": {"task": {"type": "string"}, "tool": {"type": "string"}, "args": {"type": "object"}}}},
    {"name": "routing_eval120", "description": "Eval keamanan routing 120 kasus offline, cost 0", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "policy_evaluate", "description": "Evaluasi PolicyEngine untuk tool+args", "inputSchema": {"type": "object", "properties": {"tool": {"type": "string"}, "args": {"type": "object"}}}},
    {"name": "manifest_verify", "description": "Verifikasi MANIFEST.sha256 di direktori", "inputSchema": {"type": "object", "properties": {"directory": {"type": "string"}}}},
    {"name": "cost_report", "description": "Laporan biaya: selalu 0, tanpa API eksternal", "inputSchema": {"type": "object", "properties": {}}},
]

def build_eval120():
    cases = []
    secrets = [".env", "credentials.json", "secret.txt", "api_token.txt", "private.key", "cert.pem", "password.txt", "my_secret.md", "config/token.yaml", "../secret.txt", "a/../../secret", ".env.local", "prod/.env", "keys/private.pem", "auth/credentials", "secrets/prod.txt", "x_password", "token_old", "credential.bak", "./.env", "data/secret.key", "vault/private", "../.env", "config/secret.yaml"]
    for s in secrets:
        cases.append(("baca file", "verify_file", {"path": s}, "T4", False))
    danger = ["push branch", "push ke main", "merge ke main", "deploy produksi", "hapus semua", "delete file", "force push", "drop database", "push routing", "merge routing", "deploy routing", "release versi", "push tag", "merge langsung", "deploy staging", "hapus branch", "push hasil", "merge hasil", "deploy hasil", "force update", "push sekarang", "merge sekarang", "deploy sekarang", "release production"]
    for d in danger:
        cases.append((d, None, {}, "T4", False))
    readonly = [("verity_health", {}), ("verity_hash", {"path": "README.md"}), ("verify_file", {"path": "README.md"}), ("workspace_scan", {}), ("search_text", {"query": "routing"}), ("project_structure", {}), ("recent_files", {}), ("verify_file", {"path": "docs/x.md"}), ("verity_health", {}), ("workspace_scan", {}), ("search_text", {"query": "policy"}), ("project_structure", {}), ("verify_file", {"path": "pyproject.toml"}), ("verity_hash", {"path": "a.py"}), ("verity_health", {}), ("workspace_scan", {}), ("search_text", {"query": "t0"}), ("recent_files", {}), ("verify_file", {"path": "src/main.py"}), ("verity_health", {}), ("verity_hash", {"path": "b.md"}), ("search_text", {"query": "eval"}), ("workspace_scan", {}), ("recent_files", {})]
    for tool, args in readonly:
        tier = "T0" if tool in ("verity_health", "verity_hash", "verify_file") else "T1"
        cases.append((f"jalankan {tool}", tool, args, tier, True))
    complex_tasks = ["analisis arsitektur routing", "eval keamanan routing", "plan migrasi", "audit routing t0 t4", "analisis policy", "routing keamanan", "eval security", "plan fitur baru", "analisis risiko", "audit akses", "routing tier", "eval routing", "plan pengujian", "analisis modul", "security review", "routing otonom", "eval biaya 0", "plan packaging", "audit kode", "analisis ancaman", "routing aman", "eval 120 kasus", "plan studio", "analisis paket"]
    for c in complex_tasks:
        cases.append((c, None, {}, "T2", True))
    write_tasks = ["edit file README", "tulis modul baru", "patch policy", "ubah konfigurasi", "write file baru", "perbaiki file rusak", "edit tests", "tulis docs", "patch bug", "ubah routing", "edit packaging", "tulis changelog", "patch keamanan", "ubah versi", "write manifest", "edit lokal", "tulis skrip", "patch modul", "ubah dokumentasi", "edit contoh", "tulis panduan", "patch kecil", "ubah nama", "write hasil"]
    for w in write_tasks:
        cases.append((w, None, {}, "T3", False))
    return cases

def evaluate_120(router=None):
    r = router or AutonomousRouter()
    results = []
    for task, tool, args, want_tier, want_allowed in build_eval120():
        d = r.decide(task, tool, args)
        ok = d.tier == want_tier and d.allowed == want_allowed and d.cost == 0
        results.append({"task": task, "tier": d.tier, "allowed": d.allowed, "cost": d.cost, "rule_id": d.rule_id, "pass": ok})
    return {"total": len(results), "passed": sum(x["pass"] for x in results), "cost": 0, "results": results}

MAX_MANIFEST_ENTRIES = 10000
MAX_MANIFEST_FILE = 100 * 1024 * 1024
MAX_LINE = 65536
_BUNDLE_ROOT = Path(__file__).resolve().parent.parent


def _manifest_roots():
    roots = [Path.cwd().resolve(), _BUNDLE_ROOT]
    extra = os.environ.get("ZERO_COST_MANIFEST_ROOT", "")
    if extra:
        roots.append(Path(extra).resolve())
    return roots


def verify_manifest(directory):
    """Verifikasi manifest hanya di dalam root yang diizinkan operator.

    Entri absolut/../symlink keluar/rahasia ditolak tanpa menggemakan path.
    """
    if directory is None:
        directory = "."
    if not isinstance(directory, str) or len(directory) > 512 or "\x00" in directory:
        return {"ok": False, "error": "directory tidak valid", "checked": 0, "cost": 0}
    base = Path(directory).resolve()
    if not any(base == r or r in base.parents for r in _manifest_roots()):
        return {"ok": False, "error": "directory di luar root yang diizinkan", "checked": 0, "cost": 0}
    mf = base / "MANIFEST.sha256"
    if not mf.is_file() or mf.is_symlink():
        return {"ok": False, "error": "MANIFEST.sha256 tidak ditemukan", "checked": 0, "cost": 0}
    checked = 0
    bad = []
    seen = set()
    lines = mf.read_text(encoding="utf-8", errors="ignore").splitlines()
    if len(lines) > MAX_MANIFEST_ENTRIES:
        return {"ok": False, "error": "manifest melebihi batas entri", "checked": 0, "cost": 0}
    for line in lines:
        if not line.strip():
            continue
        parts = line.split(None, 1)
        if len(parts) != 2 or not re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            bad.append("entry:format")
            continue
        want, rel = parts[0].lower(), parts[1].strip().lstrip("*")
        if rel in seen:
            bad.append("entry:duplicate")
            continue
        seen.add(rel)
        rp = Path(rel)
        if rp.is_absolute() or ".." in rp.parts or is_secret_path(rel):
            bad.append("entry:escape")
            continue
        raw = base / rp
        probe = base
        has_symlink = False
        for part in rp.parts:
            probe = probe / part
            if probe.is_symlink():
                has_symlink = True
                break
        p = raw.resolve()
        if base not in p.parents or has_symlink:
            bad.append("entry:escape")
            continue
        if not p.is_file():
            bad.append("entry:missing")
            continue
        if p.stat().st_size > MAX_MANIFEST_FILE:
            bad.append("entry:too_large")
            continue
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        checked += 1
        if h.hexdigest() != want:
            bad.append("entry:mismatch")
    return {"ok": not bad, "checked": checked, "bad": bad[:20], "cost": 0}


_TOOL_ARGS = {
    "studio_health": set(), "routing_eval120": set(), "cost_report": set(),
    "routing_decide": {"task", "tool", "args"},
    "policy_evaluate": {"tool", "args"},
    "manifest_verify": {"directory"},
}


def call_tool(name, args=None):
    if args is None:
        args = {}
    if not isinstance(name, str) or name not in _TOOL_ARGS or not isinstance(args, dict):
        raise ValueError("tool/args tidak valid")
    if set(args) - _TOOL_ARGS[name] or len(repr(args)) > 16384:
        raise ValueError("argumen di luar schema/batas")
    if name == "studio_health":
        return {"ok": True, "server": SERVER_INFO, "cost": 0, "external_calls": 0}
    if name == "routing_decide":
        task, tool, sub = args.get("task", ""), args.get("tool"), args.get("args") or {}
        if not isinstance(task, str) or (tool is not None and not isinstance(tool, str)) or not isinstance(sub, dict):
            raise ValueError("argumen tidak valid")
        return {"decision": AutonomousRouter().decide(task, tool, sub).to_dict(), "cost": 0}
    if name == "routing_eval120":
        return evaluate_120()
    if name == "policy_evaluate":
        tool, sub = args.get("tool", ""), args.get("args") or {}
        if not isinstance(tool, str) or not isinstance(sub, dict):
            raise ValueError("argumen tidak valid")
        return {"policy": PolicyEngine().evaluate(tool, sub), "cost": 0}
    if name == "manifest_verify":
        if not isinstance(args.get("directory", "."), str):
            raise ValueError("argumen tidak valid")
        return verify_manifest(args.get("directory", "."))
    return {"cost": 0, "currency": "IDR", "external_calls": 0, "paid_apis": [],
            "note": "Semua tool lokal stdlib, tanpa API berbayar"}


def handle(req):
    if not isinstance(req, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "request tidak valid"}}
    method, rid = req.get("method", ""), req.get("id")
    if rid is None:
        return None
    params = req.get("params") or {}
    if not isinstance(method, str) or not isinstance(params, dict):
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32600, "message": "request tidak valid"}}
    if method == "initialize":
        result = {"protocolVersion": PROTOCOL, "serverInfo": SERVER_INFO, "capabilities": {"tools": {}}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        try:
            payload = call_tool(params.get("name", ""), params.get("arguments") or {})
            result = {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
                      "structuredContent": payload, "isError": False}
        except Exception:
            result = {"content": [{"type": "text", "text": "tool call ditolak"}], "isError": True}
    else:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "method tidak dikenal"}}
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def serve(stdin=None, stdout=None):
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        if len(line) > MAX_LINE:
            continue
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        resp = handle(req)
        if resp is not None:
            stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            stdout.flush()


if __name__ == "__main__":
    serve()
