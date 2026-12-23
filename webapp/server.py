"""Aplikasi web lokal RusaAi (lokal) + Verity MCP & Zero-Cost Studio MCP (VPS).

Arsitektur deployment: RusaAi berjalan lokal di PC pengguna; kedua MCP
berjalan remote di VPS dan diprobe lewat endpoint dari environment
variable (lihat webapp/remote_mcp.py). Tanpa endpoint terkonfigurasi,
status MCP remote jujur NOT VERIFIED. Komponen in-process yang masih
ada di bundle hanya fallback uji lokal dan dilabeli "lokal (uji)".

Server HTTP stdlib saja, bind bawaan HANYA 127.0.0.1; mode LAN
(--lan / WEBAPP_LAN=1) opt-in eksplisit untuk HP di Wi-Fi yang sama
wajib token akses LanTokenManager ber-TTL + rotasi grace (cookie
HttpOnly / header X-RusaAi-Token; URL baru tercetak saat rotasi),
tanpa aset eksternal,
tanpa endpoint shell bebas. Panggilan keluar hanya probe/call MCP
remote bila endpoint dikonfigurasi operator.
"""
import argparse
import gzip
import hashlib
import json
import os
import re
import secrets
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BUNDLE_ROOT = Path(__file__).resolve().parent.parent
WEBAPP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BUNDLE_ROOT))
# Arahkan sandbox komponen ke bundle ini (operator boleh menimpa lewat env).
os.environ.setdefault("RUSA_WORKSPACE", str(BUNDLE_ROOT))
os.environ.setdefault("RUSA_PROJECT", str(BUNDLE_ROOT))

from rusa_ai import __version__ as RUSA_VERSION  # noqa: E402
from rusa_ai.doctor import diagnose  # noqa: E402
from rusa_ai.redact import redact  # noqa: E402
from rusa_ai.routing import route_task  # noqa: E402
from zero_cost_studio.server import SERVER_INFO as STUDIO_INFO  # noqa: E402
from zero_cost_studio.server import call_tool as studio_call  # noqa: E402
from zero_cost_studio.server import evaluate_120  # noqa: E402
import verity_mcp.server as verity_server  # noqa: E402

from . import __version__ as APP_VERSION  # noqa: E402
from .remote_mcp import (  # noqa: E402
    ENV_STUDIO_TOKEN, ENV_STUDIO_URL, ENV_TIMEOUT, ENV_VERITY_TOKEN,
    ENV_VERITY_URL, call_remote_studio_policy, probe_remote,
)
from . import workers as workers_mod  # noqa: E402
from . import schedules as schedules_mod  # noqa: E402
from . import flow as flow_mod  # noqa: E402
from . import templates as templates_mod  # noqa: E402
from . import projects as projects_mod  # noqa: E402
from . import mentions as mentions_mod  # noqa: E402
from . import big_model_manual as big_manual_mod  # noqa: E402
from .lan_token_manager import LanTokenManager  # noqa: E402
from .text_attachment import analyze_text_attachment  # noqa: E402
from .features import (  # noqa: E402
    MODES, REASONING_LEVELS, big_model_status, compose_answer,
    infer_tool, load_state,
    model_status, state_path, generate_chat_answer,
    plugin_enabled, public_skills, set_plugin_enabled, set_skill_enabled,
    skill_detail,
)

HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MAX_BODY = 16384
VERITY_SSE_PORT = 8100

# Nama tool MCP Verity lokal (dari make_app() di verity_mcp/server.py),
# diverifikasi keberadaan fungsi tool_* pasangannya saat health dipanggil.
VERITY_TOOLS = {
    "verity_health": "tool_health",
    "workspace_scan": "tool_workspace_scan",
    "verify_file": "tool_verify_file",
    "search_text": "tool_search_text",
    "project_structure": "tool_project_structure",
    "verity_hash": "tool_verity_hash",
    "recent_files": "tool_recent_files",
}

_STATIC = {
    "/": (WEBAPP_DIR / "static" / "index.html", "text/html; charset=utf-8"),
    "/static/app.css": (WEBAPP_DIR / "static" / "app.css", "text/css; charset=utf-8"),
    "/static/app.js": (WEBAPP_DIR / "static" / "app.js", "text/javascript; charset=utf-8"),
}

# Cache statis di memori (isi + gzip + ETag), dibatalkan bila mtime berubah.
_STATIC_CACHE = {}


def _static_entry(path):
    file, ctype = _STATIC[path]
    mtime = file.stat().st_mtime_ns
    entry = _STATIC_CACHE.get(path)
    if entry is None or entry["mtime"] != mtime:
        data = file.read_bytes()
        entry = {"mtime": mtime, "data": data, "ctype": ctype,
                 "gzip": gzip.compress(data, compresslevel=6),
                 "etag": '"%s"' % hashlib.sha256(data).hexdigest()[:24]}
        _STATIC_CACHE[path] = entry
    return entry

_ABS_PATH_RE = re.compile(r"(?:[A-Za-z]:\\|/)(?:[^\s:'\"<>]+[/\\])+[^\s:'\"<>]*")


_SECRET_KEY_RE = re.compile(r"(?i)pass(word|wd)?$|token|secret|cookie|otp|api.?key|auth")


def _sanitize(value):
    """Redaksi secret + samarkan path absolut (jangan bocorkan struktur disk).

    Nilai numerik/bool tidak pernah diredaksi (kunci "passed" bukan password).
    """
    if isinstance(value, dict):
        return {k: ("[REDACTED]" if _SECRET_KEY_RE.search(str(k))
                    and isinstance(v, str) else _sanitize(v))
                for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize(v) for v in value]
    if isinstance(value, str):
        if value.startswith("data:image/"):
            return value  # preview gambar proyek: jangan rusak base64
        if re.match(r"https?://[^\s?#]+$", value):
            return redact(value)
        s = redact(value).replace(str(BUNDLE_ROOT), ".")
        # Samarkan hanya token yang benar-benar path absolut
        # (/a/b/c atau C:\a\b), bukan teks bebas seperti "a/b/c".
        s = re.sub(r"(?<![\w./\\-])(?:/[\w.\-]+){2,}|[A-Za-z]:\\(?:[^\s\\]+\\)+[^\s\\]*",
                   lambda m: "…/" + re.split(r"[/\\]",
                                              m.group(0).rstrip("/\\"))[-1],
                   s)
        return s
    return value


def _read_text(rel, limit=4096):
    try:
        return (BUNDLE_ROOT / rel).read_text(encoding="utf-8", errors="ignore")[:limit]
    except OSError:
        return ""


def app_info():
    pin = _read_text("VERITY-PIN.md")
    m = re.search(r"commit\s+`([0-9a-f]{7,40})`", pin)
    return {
        "app": {"name": "RusaAi + Verity + Zero-Cost Studio", "version": APP_VERSION},
        "bundle_version": _read_text("VERSION", 128).strip() or None,
        "python": "%d.%d.%d" % sys.version_info[:3],
        "bind": HOST,
        "components": {
            "rusaai": {"version": RUSA_VERSION},
            "zero_cost_studio": dict(STUDIO_INFO),
            "verity_local": {
                "module": "verity_mcp",
                "tools": sorted(VERITY_TOOLS),
                "fastmcp_available": verity_server.FastMCP is not None,
            },
            "verity_bi_pin": {
                "commit": m.group(1) if m else None,
                "note": "Verity BI penuh ter-pin tertulis dan TIDAK disalin ke bundle; "
                        "yang ter-embed adalah server verifikasi lokal verity_mcp/.",
            },
        },
        "deployment": {
            "mode": "RusaAi lokal (chat orchestrator + worker sub-chat lokal); Verity MCP + Zero-Cost Studio MCP remote (VPS)",
            "rusaai": {"location": "lokal"},
            "verity_mcp": {"location": "remote (VPS)", "env_url": ENV_VERITY_URL,
                           "env_token": ENV_VERITY_TOKEN,
                           "configured": bool(os.environ.get(ENV_VERITY_URL, "").strip())},
            "zero_cost_studio_mcp": {
                "location": "remote (VPS)", "env_url": ENV_STUDIO_URL,
                "env_token": ENV_STUDIO_TOKEN,
                "configured": bool(os.environ.get(ENV_STUDIO_URL, "").strip())},
            "env_timeout": ENV_TIMEOUT,
            "flow": {"feature": "Mode Flow (fitur premium RusaAi, bukan Google Flow)",
                     "mode": flow_mod.flow_mode(),
                     "note": "Mode Flow = VPS sendiri (kedua MCP + worker "
                             "berat + jadwal di VPS); VPS Mode Flow nyata belum "
                             "terverifikasi hidup"},
            "local_fallback": "komponen in-process bundle = lokal (uji), "
                              "bukan deployment final",
        },
        "cost_idr": 0,
        "external_calls": "hanya probe/call MCP remote bila endpoint "
                          "dikonfigurasi operator",
    }


def _verity_health():
    tools = [name for name, fn in sorted(VERITY_TOOLS.items())
             if callable(getattr(verity_server, fn, None))]
    s = socket.socket()
    s.settimeout(1.0)
    try:
        s.connect((HOST, VERITY_SSE_PORT))
        sse_open = True
    except OSError:
        sse_open = False
    finally:
        s.close()
    health = verity_server.tool_health()
    return {
        "ok": health.get("status") == "ok" and len(tools) == len(VERITY_TOOLS),
        "health": health,
        "tools": tools,
        "tools_expected": len(VERITY_TOOLS),
        "transport": "in-process (fungsi tool verity_mcp lokal)",
        "mcp_sse_port": VERITY_SSE_PORT,
        "mcp_sse_listening": sse_open,
        "fastmcp_available": verity_server.FastMCP is not None,
    }


def app_health():
    out = {"timestamp": int(time.time()), "app_version": APP_VERSION,
           "bundle_version": _read_text("VERSION", 128).strip() or None}
    try:
        doctor = diagnose(workspace=str(BUNDLE_ROOT))
        out["rusaai"] = {"ok": bool(doctor.get("ok")), "doctor": doctor,
                         "location": "lokal", "source": "lokal"}
    except Exception as e:  # kegagalan dilaporkan jujur, bukan disembunyikan
        out["rusaai"] = {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}
    try:
        studio = studio_call("studio_health")
        out["zero_cost_studio"] = {"ok": bool(studio.get("ok")), **studio,
                                   "source": "lokal (uji)"}
    except Exception as e:
        out["zero_cost_studio"] = {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}
    try:
        out["verity"] = {**_verity_health(), "source": "lokal (uji)"}
    except Exception as e:
        out["verity"] = {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}
    state = load_state()
    def _probe(plugin_id, label, env_url, env_token):
        if not plugin_enabled(plugin_id, state):
            return {"label": label, "location": "remote (VPS)",
                    "source": "remote VPS", "env_url": env_url,
                    "env_token": env_token, "configured": bool(
                        os.environ.get(env_url, "").strip()),
                    "auth_configured": bool(os.environ.get(env_token, "").strip()),
                    "endpoint": None, "ok": False, "tools": [], "tool_count": 0,
                    "enabled": False, "status": "NONAKTIF",
                    "detail": "saklar plugin nonaktif di UI; endpoint tidak di-probe"}
        result = probe_remote(label, env_url, env_token)
        result["enabled"] = True
        return result
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_verity = pool.submit(_probe, "verity_mcp", "Verity MCP",
                               ENV_VERITY_URL, ENV_VERITY_TOKEN)
        f_studio = pool.submit(_probe, "zero_cost_studio_mcp",
                               "Zero-Cost Studio MCP",
                               ENV_STUDIO_URL, ENV_STUDIO_TOKEN)
        verity_remote, studio_remote = f_verity.result(), f_studio.result()
    out["plugins"] = {pid: plugin_enabled(pid, state) for pid in
                      ("verity_mcp", "zero_cost_studio_mcp", "studio_bridge")}
    out["model_local"] = model_status()
    out["big_model"] = big_model_status()
    out["big_model_manual"] = big_manual_mod.manual_status()
    out["deployment"] = {
        "mode": "RusaAi lokal; Verity MCP + Zero-Cost Studio MCP remote (VPS)",
        "rusaai": {"location": "lokal", "source": "lokal",
                   "ok": out["rusaai"].get("ok", False)},
        "verity_mcp": verity_remote,
        "zero_cost_studio_mcp": studio_remote,
        "local_fallback": "zero_cost_studio + verity in-process = lokal (uji), "
                          "bukan deployment final",
    }
    out["remote_ok"] = bool(verity_remote.get("ok") and studio_remote.get("ok"))
    out["flow"] = flow_mod.flow_chat_label()
    doctor = (out["rusaai"].get("doctor") or {})
    out["core_ok"] = bool(doctor.get("core_ok"))
    out["optional_missing"] = doctor.get("optional_missing") or []
    out["summary"] = (
        "inti lokal PASS; opsional belum ada: %s; MCP remote %s"
        % (", ".join(out["optional_missing"]) or "tidak ada",
           "TERHUBUNG" if out["remote_ok"] else "NOT VERIFIED"))
    out["ok"] = bool(out["rusaai"].get("ok") and out["remote_ok"])
    return _sanitize(out)


def plugins_payload():
    health = app_health()
    dep = health["deployment"]
    bridge_file = BUNDLE_ROOT / "rusa_ai" / "studio_bridge.py"
    state = load_state()
    return {"ok": True, "plugins": [
        {"id": "verity_mcp", "name": "Verity MCP", "kind": "MCP eksternal — layanan terpisah di VPS (UI RusaAi hanya klien)",
         "enabled": plugin_enabled("verity_mcp", state),
         "status": dep["verity_mcp"].get("status"),
         "detail": dep["verity_mcp"].get("detail"),
         "tools": dep["verity_mcp"].get("tools", []),
         "configured": dep["verity_mcp"].get("configured", False)},
        {"id": "zero_cost_studio_mcp", "name": "Zero-Cost Studio MCP",
         "kind": "MCP eksternal — layanan terpisah di VPS (UI RusaAi hanya klien)",
         "enabled": plugin_enabled("zero_cost_studio_mcp", state),
         "status": dep["zero_cost_studio_mcp"].get("status"),
         "detail": dep["zero_cost_studio_mcp"].get("detail"),
         "tools": dep["zero_cost_studio_mcp"].get("tools", []),
         "configured": dep["zero_cost_studio_mcp"].get("configured", False)},
        {"id": "studio_bridge", "name": "Studio Bridge (lokal)",
         "kind": "modul lokal bundle (bukan MCP; bukan deployment final)",
         "enabled": plugin_enabled("studio_bridge", state),
         "status": "TERSEDIA" if bridge_file.is_file() else "NOT VERIFIED",
         "detail": ("modul rusa_ai/studio_bridge.py ada di bundle; "
                    "tidak dijalankan dari UI ini" if bridge_file.is_file()
                    else "modul studio_bridge tidak ditemukan di bundle"),
         "tools": [], "configured": bridge_file.is_file()},
    ]}


def chat_payload(data):
    message = data.get("message", "")
    mode = data.get("mode", "otomatis")
    if not isinstance(message, str) or not message.strip():
        raise ValueError("message wajib teks tidak kosong")
    if len(message) > 2000:
        raise ValueError("message maks 2000 karakter")
    if mode not in MODES:
        raise ValueError("mode tidak valid")
    tool = infer_tool(message)
    decision = route_task(message, tool, {}).to_dict()
    policy = None
    if mode in ("otomatis", "policy") and tool:
        result = studio_call("policy_evaluate", {"tool": tool, "args": {}})
        policy = result.get("policy") if isinstance(result, dict) else None
    jalur = data.get("jalur", "lokal")
    if jalur not in ("lokal", "finishing"):
        raise ValueError("jalur tidak valid")
    # Tingkat reasoning dari kotak pemilih di kolom chat adalah sumber
    # kebenaran; "jalur" lama tetap diterima untuk kompatibilitas.
    level = data.get("reasoning_level")
    if level is None:
        level = "standar" if jalur == "finishing" else "lokal"
    if level not in REASONING_LEVELS:
        raise ValueError("reasoning_level tidak valid")
    jalur = "lokal" if level == "lokal" else "finishing"
    state = load_state()
    plugins_on = sum(1 for pid in ("verity_mcp", "zero_cost_studio_mcp",
                                   "studio_bridge")
                     if plugin_enabled(pid, state))
    skills = public_skills()
    skills_on = sum(1 for s in skills if s["enabled"])
    model = model_status()
    answer = compose_answer(message, mode, decision, policy, model,
                            plugins_on, skills_on)
    answer, answer_source = generate_chat_answer(message, answer)
    big = big_model_status()
    reasoning = {"jalur_diminta": jalur, "jalur_dipakai": "lokal",
                 "reasoning_level": level,
                 "reasoning_label": REASONING_LEVELS[level]["label"],
                 "max_tokens": REASONING_LEVELS[level]["max_tokens"],
                 "status": "completed_local", "big_model": big,
                 "reasoning_summary": None}
    if jalur == "finishing":
        try:
            from rusa_ai.audit import AuditLog
            from rusa_ai.hybrid import BigModelHTTP, HybridOrchestrator
            audit_path = state_path().parent / "audit.jsonl"
            audit_path.parent.mkdir(parents=True, exist_ok=True)
            http = BigModelHTTP()
            budget = REASONING_LEVELS[level]["max_tokens"] or 1024

            class _BudgetModel:
                """Petakan tingkat reasoning ke anggaran token nyata."""

                def generate(self, prompt, max_tokens=1024, temperature=0.0):
                    return http.generate(prompt, max_tokens=budget,
                                         temperature=temperature)

            orch = HybridOrchestrator(
                big_model=_BudgetModel() if http.configured else None,
                audit=AuditLog(str(audit_path)), allow_external=False)
            fin = orch.finish(message, local_draft=answer,
                              evidence={"decision": decision,
                                        "policy": policy})
        except Exception as e:
            fin = {"status": "finishing_failed",
                   "error": "%s: %s" % (type(e).__name__, str(e)[:200])}
        reasoning["status"] = fin.get("status")
        reasoning["hybrid_decision"] = fin.get("decision")
        if fin.get("status") == "completed_hybrid":
            reasoning["jalur_dipakai"] = "finishing model besar"
            reasoning["reasoning_summary"] = fin.get("reasoning_summary")
            answer = fin.get("answer") or answer
            if fin.get("reasoning_summary"):
                answer += "\n\nRingkasan reasoning model besar: " + fin["reasoning_summary"]
            if fin.get("risks"):
                answer += "\n\nRisiko: " + "; ".join(fin["risks"])
            if fin.get("next_steps"):
                answer += "\n\nLangkah berikut: " + "; ".join(fin["next_steps"])
        elif fin.get("status") == "BLOCKED_NEEDS_BIG_MODEL":
            answer += ("\n\nReasoning model besar: BLOCKED_NEEDS_BIG_MODEL — "
                       "model besar belum terkonfigurasi lewat env "
                       "(RUSA_BIG_MODEL_URL https + RUSA_BIG_MODEL). "
                       "Jawaban di atas tetap dari jalur lokal; tidak ada "
                       "reasoning model besar yang diklaim.")
        elif fin.get("status") == "completed_local":
            answer += ("\n\nReasoning model besar tidak dipakai: tugas ini "
                       "cukup dikerjakan lokal menurut logika hybrid.")
        elif fin.get("status") in ("denied", "needs_approval"):
            answer += ("\n\nModel besar tidak dipanggil: keputusan lokal "
                       "%s tetap berlaku." % fin.get("status"))
        else:
            answer += ("\n\nFinishing model besar gagal (%s); jawaban lokal "
                       "tetap dipakai." % (fin.get("error") or fin.get("status")))
    reasoning["jalur_label"] = reasoning["jalur_dipakai"]
    flow_label = flow_mod.flow_chat_label()
    if flow_label["degradation"]:
        answer += ("\n\nMode Flow (premium RusaAi) dipilih tetapi VPS "
                   "Flow belum terhubung (%s): premium belum aktif, "
                   "degradasi partial_or_blocked; jawaban ini tetap "
                   "dikerjakan lokal." % flow_label["vps_status"])
    mention_results = mentions_mod.resolve_mentions(
        data.get("mentions"), message,
        processor=lambda text: chat_payload(
            {"message": text, "mode": "otomatis",
             "reasoning_level": level}))
    if mention_results:
        answer += "\n\nMention yang dipanggil:\n" + "\n".join(
            "- @%s [%s] %s" % (r.get("name") or r["id"], r["status"],
                                r["detail"]) for r in mention_results)
    verdict = ("DIIZINKAN" if decision["allowed"] else
               "PERLU PERSETUJUAN" if decision["requires_approval"] else "DITOLAK")
    return {"ok": True, "answer": answer, "mode": mode,
            "answer_kind": answer_source,
            "answer_source": answer_source,
            "model_local": model, "big_model": big,
            "reasoning": reasoning, "cost": 0,
            "meta": {"tier": decision["tier"], "verdict": verdict,
                     "route": decision["route"], "rule_id": decision["rule_id"],
                     "tool": decision.get("tool"),
                     "policy_decision": (policy or {}).get("decision")
                     or decision.get("policy_decision"),
                     "jalur": reasoning["jalur_dipakai"],
                     "reasoning_status": reasoning["status"],
                     "reasoning_level": level,
                     "flow_mode": flow_label["mode"],
                     "flow_vps_status": flow_label["vps_status"],
                     "flow_degradation": flow_label["degradation"],
                     "plugins_active": plugins_on,
                     "skills_active": skills_on, "skills_total": len(skills)},
            "decision": decision, "policy": policy,
            "mentions": mention_results}


def attachment_payload(data):
    """Analisis lampiran composer (isi, bukan ekstensi) untuk UI."""
    import base64 as _b64
    filename = data.get("filename", "")
    content_b64 = data.get("content_b64", "")
    if not isinstance(filename, str) or not filename.strip() \
            or len(filename) > 255:
        raise ValueError("filename lampiran tidak valid")
    if not isinstance(content_b64, str) or not content_b64:
        raise ValueError("content_b64 lampiran wajib ada")
    try:
        raw = _b64.b64decode(content_b64, validate=True)
    except Exception:
        raise ValueError("isi lampiran bukan base64 sah")
    result = analyze_text_attachment(filename.strip(), raw)
    if result["ok"] and result["truncated"]:
        label = "terpotong"
    elif result["ok"]:
        label = "terbaca"
    else:
        label = "ditolak"
    return {"ok": True, "filename": filename.strip(),
            "status_label": label, "analysis": result,
            "note": ("lampiran teks terbaca lokal; pratinjau disertakan "
                     "saat kirim" if result["ok"] else
                     "lampiran tidak didukung analisis teks; isinya "
                     "TIDAK dianalisis model, hanya nama dicatat")}


_API_LOCK = threading.RLock()


class Handler(BaseHTTPRequestHandler):
    server_version = "RusaWebApp/" + APP_VERSION
    timeout = 10

    def log_message(self, fmt, *args):  # log ringkas tanpa query string
        sys.stderr.write("%s %s\n" % (self.command, urlparse(self.path).path))

    def _send(self, code, body, content_type, cache="no-store", etag=None,
              pre_gzipped=None):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        accepts_gzip = "gzip" in (self.headers.get("Accept-Encoding") or "")
        use_gzip = accepts_gzip and len(data) >= 512
        if use_gzip:
            data = pre_gzipped if pre_gzipped is not None else gzip.compress(
                data, compresslevel=6)
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        if etag:
            self.send_header("ETag", etag)
        if use_gzip:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; script-src 'self'; style-src 'self'; "
                         "img-src 'self' data:; connect-src 'self'; base-uri 'none'; "
                         "frame-ancestors 'none'")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _json(self, code, payload):
        self._send(code, json.dumps(_sanitize(payload), ensure_ascii=False),
                   "application/json; charset=utf-8")

    def _read_json(self, limit=MAX_BODY):
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            raise ValueError("Content-Type harus application/json")
        length = self.headers.get("Content-Length")
        if length is None or not length.isdigit():
            raise ValueError("Content-Length tidak valid")
        n = int(length)
        if n > limit:
            raise OverflowError("body melebihi batas %d byte" % limit)
        raw = self.rfile.read(n)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("body JSON harus objek")
        return data

    def _host_ok(self):
        """Anti DNS-rebinding: Host harus loopback/LAN mesin ini."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        host = host.strip("[]").lower()
        if host in ("127.0.0.1", "localhost", "::1"):
            return True
        if self._lan_manager() and host in lan_addresses():
            return True
        return False

    def _lan_manager(self):
        return getattr(self.server, "lan_token_manager", None)

    def _authorized(self):
        manager = self._lan_manager()
        if manager is None:
            return True
        if manager.verify(self.headers.get("X-RusaAi-Token") or ""):
            return True
        cookie = self.headers.get("Cookie") or ""
        for part in cookie.split(";"):
            name, _, value = part.strip().partition("=")
            if name == "rusaai_lan" and manager.verify(value):
                return True
        return False

    def _require_auth(self):
        """True bila boleh lanjut; selain itu kirim 401/redirect cookie."""
        manager = self._lan_manager()
        if manager is None or self._authorized():
            return True
        qs = parse_qs(urlparse(self.path).query)
        given = (qs.get("token") or [""])[0]
        if given and manager.verify(given):
            self.send_response(303)
            self.send_header("Location", "/")
            self.send_header(
                "Set-Cookie",
                "rusaai_lan=%s; Path=/; HttpOnly; SameSite=Strict" % given)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return False
        self._json(401, {"ok": False,
                         "error": "token akses LAN tidak sah atau "
                                  "kedaluwarsa: buka URL bertoken terbaru "
                                  "yang dicetak server di PC (token "
                                  "berotasi berkala)"})
        return False

    def do_GET(self):
        if not self._host_ok():
            self._json(403, {"ok": False, "error": "Host tidak dikenal"})
            return
        if urlparse(self.path).path.startswith("/api/"):
            with _API_LOCK:
                return self._do_GET()
        return self._do_GET()

    def _do_GET(self):
        if not self._require_auth():
            return
        path = urlparse(self.path).path
        try:
            if path in _STATIC:
                entry = _static_entry(path)
                if self.headers.get("If-None-Match") == entry["etag"]:
                    self.send_response(304)
                    self.send_header("ETag", entry["etag"])
                    self.send_header("Cache-Control",
                                     "no-cache" if path == "/"
                                     else "private, max-age=3600")
                    self.end_headers()
                else:
                    self._send(200, entry["data"], entry["ctype"],
                               cache="no-cache" if path == "/"
                               else "private, max-age=3600",
                               etag=entry["etag"],
                               pre_gzipped=entry["gzip"])
            elif path == "/api/health":
                self._json(200, app_health())
            elif path == "/api/info":
                self._json(200, app_info())
            elif path == "/api/cost":
                self._json(200, {**studio_call("cost_report"),
                                 "source": "lokal (uji)"})
            elif path == "/api/plugins":
                self._json(200, plugins_payload())
            elif path == "/api/skills":
                q = parse_qs(urlparse(self.path).query).get("q", [""])[0][:100]
                skills = public_skills(q)
                self._json(200, {"ok": True, "total": len(skills),
                                 "skills": skills[:200],
                                 "note": "saklar skill = preferensi lokal RusaAi; "
                                         "belum tentu mengubah Muse/agent lain"})
            elif path == "/api/skills/detail":
                sid = parse_qs(urlparse(self.path).query).get("id", [""])[0]
                detail = skill_detail(sid)
                if detail is None:
                    self._json(404, {"ok": False, "error": "skill tidak ditemukan"})
                else:
                    self._json(200, {"ok": True, "skill": detail})
            elif path in ("/api/workers", "/api/tasks"):
                self._json(200, workers_mod.workers_payload())
            elif path == "/api/schedules":
                self._json(200, schedules_mod.schedules_payload())
            elif path == "/api/flow":
                self._json(200, flow_mod.flow_status())
            elif path == "/api/templates":
                qs = parse_qs(urlparse(self.path).query)
                self._json(200, templates_mod.list_templates(
                    qs.get("q", [""])[0][:100], qs.get("category", [""])[0]))
            elif path == "/api/templates/export":
                self._json(200, templates_mod.export_templates())
            elif path == "/api/projects":
                self._json(200, projects_mod.list_projects())
            elif path == "/api/projects/detail":
                pid = parse_qs(urlparse(self.path).query).get("id", [""])[0]
                detail = projects_mod.project_detail(pid)
                self._json(200 if detail else 404,
                           detail or {"ok": False, "error": "proyek tidak ditemukan"})
            elif path == "/api/mentions":
                qs = parse_qs(urlparse(self.path).query)
                self._json(200, mentions_mod.catalog(
                    qs.get("q", [""])[0][:100],
                    qs.get("project_id", [None])[0] or None))
            elif path == "/api/projects/summary":
                pid = parse_qs(urlparse(self.path).query).get("id", [""])[0]
                self._json(200, projects_mod.project_summary(pid))
            elif path == "/api/projects/search":
                qs = parse_qs(urlparse(self.path).query)
                self._json(200, projects_mod.search_project(
                    qs.get("project_id", [""])[0], qs.get("q", [""])[0]))
            elif path == "/api/projects/agents":
                pid = parse_qs(urlparse(self.path).query).get("project_id", [""])[0]
                self._json(200, projects_mod.list_agents(pid))
            elif path == "/api/projects/chat":
                qs = parse_qs(urlparse(self.path).query)
                detail = projects_mod.chat_detail(
                    qs.get("project_id", [""])[0], qs.get("chat_id", [""])[0])
                self._json(200 if detail else 404,
                           detail or {"ok": False, "error": "chat proyek tidak ditemukan"})
            elif path == "/api/workers/detail":
                qs = parse_qs(urlparse(self.path).query)
                wid = qs.get("id", [""])[0]
                limit = qs.get("limit", [None])[0]
                offset = qs.get("offset", ["0"])[0]
                if limit is not None and not limit.isdigit():
                    raise ValueError("limit tidak valid")
                if not offset.isdigit():
                    raise ValueError("offset tidak valid")
                detail = workers_mod.worker_detail(
                    wid, limit=int(limit) if limit is not None else None,
                    offset=int(offset))
                if detail is None:
                    self._json(404, {"ok": False, "error": "worker tidak ditemukan"})
                else:
                    self._json(200, detail)
            elif path == "/api/prefs":
                state = load_state()
                self._json(200, {"ok": True, "prefs": {
                    k: state.get(k) for k in
                    ("plugins", "skills", "flow_mode", "ui")}})
            elif path == "/api/big-model":
                self._json(200, {"ok": True, "big_model": big_model_status(),
                                 "big_model_manual":
                                     big_manual_mod.manual_status()})
            elif path == "/api/big-model/manual":
                self._json(200, {"ok": True,
                                 **big_manual_mod.manual_status()})
            elif path == "/api/model":
                self._json(200, {"ok": True, "model_local": model_status()})
            elif path == "/api/manifest":
                self._json(200, {**studio_call("manifest_verify",
                                               {"directory": str(BUNDLE_ROOT)}),
                                 "source": "lokal (uji)"})
            else:
                self._json(404, {"ok": False, "error": "endpoint tidak ditemukan"})
        except ValueError as e:
            self._json(400, {"ok": False, "error": str(e)[:200]})
        except Exception as e:
            self._json(500, {"ok": False, "error": "%s: %s" % (type(e).__name__, e)})

    def do_HEAD(self):
        self.do_GET()

    def do_POST(self):
        if not self._host_ok():
            self._json(403, {"ok": False, "error": "Host tidak dikenal"})
            return
        with _API_LOCK:
            return self._do_POST()

    def _do_POST(self):
        if not self._require_auth():
            return
        path = urlparse(self.path).path
        try:
            data = self._read_json(
                templates_mod.MAX_IMPORT_BYTES + 1024
                if path == "/api/templates/import"
                else 1500000 if path == "/api/projects/sources"
                else 65536 if path == "/api/big-model/manual/import"
                else 32768 if path == "/api/big-model/manual/packet"
                else 2900000 if path == "/api/attachments/analyze"
                else MAX_BODY)
            if path == "/api/chat":
                self._json(200, chat_payload(data))
            elif path == "/api/attachments/analyze":
                self._json(200, attachment_payload(data))
            elif path == "/api/lan/rotate":
                manager = self._lan_manager()
                if manager is None:
                    self._json(409, {"ok": False, "error":
                                     "mode LAN tidak aktif"})
                elif self.client_address[0] not in ("127.0.0.1", "::1"):
                    self._json(403, {"ok": False, "error":
                                     "rotasi token hanya dari PC ini "
                                     "(loopback)"})
                else:
                    new_token = manager.rotate()
                    _print_lan_urls(self.server, new_token,
                                    "Token LAN dirotasi")
                    self._json(200, {"ok": True, "rotated": True,
                                     "expires_in_seconds":
                                         manager.seconds_until_expiry(),
                                     "grace_seconds": manager.grace_seconds,
                                     "note": "URL bertoken baru dicetak "
                                             "di konsol PC; token lama "
                                             "sah selama grace"})
            elif path == "/api/big-model/manual/packet":
                self._json(200, big_manual_mod.create_packet(
                    data.get("provider", ""),
                    data.get("task", data.get("message", "")),
                    local_draft=data.get("local_draft", ""),
                    reasoning_level=data.get("reasoning_level"),
                    project_id=data.get("project_id")))
            elif path == "/api/big-model/manual/import":
                self._json(200, big_manual_mod.import_answer(
                    data.get("provider", ""), data.get("model", ""),
                    data.get("answer", data.get("text", "")),
                    project_id=data.get("project_id"),
                    task_id=data.get("task_id")))
            elif path == "/api/plugins/toggle":
                enabled = data.get("enabled")
                if not isinstance(enabled, bool):
                    raise ValueError("enabled wajib boolean")
                state = set_plugin_enabled(data.get("id", ""), enabled)
                self._json(200, {"ok": True, "plugins": state["plugins"]})
            elif path == "/api/skills/toggle":
                enabled = data.get("enabled")
                if not isinstance(enabled, bool):
                    raise ValueError("enabled wajib boolean")
                state = set_skill_enabled(data.get("id", ""), enabled)
                self._json(200, {"ok": True, "skills": state["skills"]})
            elif path == "/api/route":
                task, tool = data.get("task", ""), data.get("tool")
                if not isinstance(task, str) or len(task) > 2000:
                    raise ValueError("task harus teks maks 2000 karakter")
                if tool is not None and (not isinstance(tool, str) or len(tool) > 64):
                    raise ValueError("tool tidak valid")
                decision = route_task(task, tool or None, {}).to_dict()
                self._json(200, {"ok": True, "decision": decision, "cost": 0,
                                 "source": "lokal"})
            elif path == "/api/policy":
                tool, args = data.get("tool", ""), data.get("args") or {}
                if not isinstance(tool, str) or not tool or len(tool) > 64:
                    raise ValueError("tool wajib teks maks 64 karakter")
                if not isinstance(args, dict):
                    raise ValueError("args harus objek")
                self._json(200, {"ok": True, "source": "lokal (uji)",
                                 **studio_call("policy_evaluate",
                                               {"tool": tool, "args": args})})
            elif path == "/api/policy-remote":
                tool, args = data.get("tool", ""), data.get("args") or {}
                if not isinstance(tool, str) or not tool or len(tool) > 64:
                    raise ValueError("tool wajib teks maks 64 karakter")
                if not isinstance(args, dict):
                    raise ValueError("args harus objek")
                if not plugin_enabled("zero_cost_studio_mcp"):
                    self._json(409, {"ok": False, "status": "NONAKTIF",
                                     "source": "remote VPS",
                                     "detail": "plugin Zero-Cost Studio MCP "
                                               "nonaktif di UI; tidak dipanggil"})
                    return
                result = call_remote_studio_policy(tool, args)
                self._json(200 if result.get("ok") else 409, result)
            elif path == "/api/workers":
                self._json(200, workers_mod.create_worker(
                    data.get("name", ""), data.get("role", ""),
                    data.get("charter", "")))
            elif path == "/api/workers/archive":
                if not isinstance(data.get("archived"), bool):
                    raise ValueError("archived wajib boolean")
                self._json(200, workers_mod.archive_worker(
                    data.get("id", ""), data["archived"]))
            elif path == "/api/workers/rename":
                self._json(200, workers_mod.rename_worker(
                    data.get("id", ""), data.get("name", "")))
            elif path == "/api/workers/delete":
                self._json(200, workers_mod.delete_worker(data.get("id", "")))
            elif path == "/api/orchestrator/assign":
                self._json(200, workers_mod.assign_task(
                    data.get("worker_id", ""), data.get("task", ""),
                    parent_id=data.get("parent_id"),
                    depends_on=data.get("depends_on"),
                    timeout_sec=data.get("timeout_sec"),
                    max_retries=data.get("max_retries"),
                    idempotency_key=data.get("idempotency_key")))
            elif path == "/api/schedules":
                self._json(200, schedules_mod.create_schedule(data))
            elif path == "/api/schedules/update":
                self._json(200, schedules_mod.update_schedule(
                    data.get("id", ""), data))
            elif path == "/api/schedules/delete":
                self._json(200, schedules_mod.delete_schedule(
                    data.get("id", "")))
            elif path == "/api/flow/mode":
                flow_mod.set_flow_mode(data.get("mode", ""))
                self._json(200, flow_mod.flow_status())
            elif path == "/api/templates":
                self._json(200, templates_mod.create_template(data))
            elif path == "/api/templates/update":
                self._json(200, templates_mod.update_template(
                    data.get("id", ""), data))
            elif path == "/api/templates/duplicate":
                self._json(200, templates_mod.duplicate_template(data.get("id", "")))
            elif path == "/api/templates/delete":
                self._json(200, templates_mod.delete_template(data.get("id", "")))
            elif path == "/api/templates/from-existing":
                self._json(200, templates_mod.create_from_existing(
                    data.get("kind", ""), data.get("source_id", "")))
            elif path == "/api/templates/import":
                self._json(200, templates_mod.import_templates(data))
            elif path == "/api/projects":
                self._json(200, projects_mod.create_project(
                    data.get("name", ""), data.get("instructions", "")))
            elif path == "/api/projects/update":
                self._json(200, projects_mod.update_project(
                    data.get("id", ""), data.get("name", ""),
                    data.get("instructions", "")))
            elif path == "/api/projects/delete":
                self._json(200, projects_mod.delete_project(data.get("id", "")))
            elif path == "/api/projects/sources":
                self._json(200, projects_mod.upload_source(
                    data.get("project_id", ""), data.get("filename", ""),
                    data.get("content_b64", "")))
            elif path == "/api/projects/sources/delete":
                self._json(200, projects_mod.delete_source(
                    data.get("project_id", ""), data.get("source_id", "")))
            elif path == "/api/projects/chats":
                self._json(200, projects_mod.create_chat(
                    data.get("project_id", ""), data.get("title", "")))
            elif path == "/api/projects/chat":
                result = projects_mod.project_chat(
                    data.get("project_id", ""), data.get("chat_id", ""),
                    data.get("message", ""),
                    data.get("reasoning_level", "lokal"))
                mention_results = mentions_mod.resolve_mentions(
                    data.get("mentions"), data.get("message", ""),
                    project_id=data.get("project_id", ""))
                if mention_results:
                    result["answer"] += "\n\nMention yang dipanggil:\n" + \
                        "\n".join("- @%s [%s] %s" % (
                            r.get("name") or r["id"], r["status"], r["detail"])
                            for r in mention_results)
                result["mentions"] = mention_results
                self._json(200, result)
            elif path == "/api/projects/agents/suggest":
                self._json(200, projects_mod.suggest_agent(
                    data.get("project_id", ""), data.get("need", "")))
            elif path == "/api/mentions":
                qs = parse_qs(urlparse(self.path).query)
                self._json(200, mentions_mod.catalog(
                    qs.get("q", [""])[0][:100],
                    qs.get("project_id", [None])[0] or None))
            elif path == "/api/projects/summary":
                pid = parse_qs(urlparse(self.path).query).get("id", [""])[0]
                self._json(200, projects_mod.project_summary(pid))
            elif path == "/api/projects/search":
                qs = parse_qs(urlparse(self.path).query)
                self._json(200, projects_mod.search_project(
                    qs.get("project_id", [""])[0], qs.get("q", [""])[0]))
            elif path == "/api/projects/agents":
                self._json(200, projects_mod.create_agent(
                    data.get("project_id", ""), data))
            elif path == "/api/projects/agents/update":
                self._json(200, projects_mod.update_agent(
                    data.get("project_id", ""), data.get("agent_id", ""), data))
            elif path == "/api/projects/agents/duplicate":
                self._json(200, projects_mod.duplicate_agent(
                    data.get("project_id", ""), data.get("agent_id", "")))
            elif path == "/api/projects/agents/delete":
                self._json(200, projects_mod.delete_agent(
                    data.get("project_id", ""), data.get("agent_id", "")))
            elif path == "/api/projects/agents/assign":
                result = projects_mod.assign_agent(
                    data.get("project_id", ""), data.get("agent_id", ""),
                    data.get("task", ""))
                self._json(200 if result.get("ok") else 409, result)
            elif path == "/api/projects/agents/save-template":
                self._json(200, projects_mod.save_agent_template(
                    data.get("project_id", ""), data.get("agent_id", "")))
            elif path == "/api/projects/agents/from-template":
                self._json(200, projects_mod.create_agent_from_template(
                    data.get("project_id", ""), data.get("template_id", "")))
            elif path == "/api/schedules/run-now":
                self._json(200, schedules_mod.run_now(
                    data.get("id", ""), _processor_factory))
            elif path == "/api/tasks/retry":
                self._json(200, workers_mod.retry_task(
                    data.get("task_id", ""),
                    data.get("reason") or "retry manual operator"))
            elif path == "/api/tasks/cancel":
                self._json(200, workers_mod.cancel_task(
                    data.get("task_id", ""),
                    data.get("reason") or "dibatalkan operator"))
            elif path == "/api/tasks/transition":
                self._json(200, workers_mod.transition_task(
                    data.get("task_id", ""), data.get("to", ""),
                    data.get("reason", "")))
            elif path == "/api/workers/process":
                jalur = data.get("jalur", "lokal")
                if jalur not in ("lokal", "finishing"):
                    raise ValueError("jalur tidak valid")
                level = data.get("reasoning_level")
                if level is not None and level not in REASONING_LEVELS:
                    raise ValueError("reasoning_level tidak valid")
                self._json(200, workers_mod.process_task(
                    data.get("task_id", ""),
                    lambda text: chat_payload(
                        {"message": text, "mode": "otomatis",
                         "jalur": jalur, "reasoning_level": level})))
            elif path == "/api/handoffs/qc":
                self._json(200, workers_mod.qc_review(
                    data.get("task_id", ""), data.get("qc_worker_id", "")))
            elif path == "/api/handoffs/complete":
                self._json(200, workers_mod.complete_task(
                    data.get("task_id", "")))
            elif path == "/api/eval120":
                result = evaluate_120()
                failures = [r for r in result["results"] if not r["pass"]]
                self._json(200, {"ok": not failures, "total": result["total"],
                                 "passed": result["passed"], "cost": result["cost"],
                                 "source": "lokal (uji)",
                                 "failures": failures[:20]})
            else:
                self._json(404, {"ok": False, "error": "endpoint tidak ditemukan"})
        except OverflowError as e:
            self._json(413, {"ok": False, "error": str(e)})
        except (ValueError, json.JSONDecodeError, UnicodeDecodeError) as e:
            self._json(400, {"ok": False, "error": str(e)[:200]})
        except Exception as e:
            self._json(500, {"ok": False, "error": "%s: %s" % (type(e).__name__, e)})

    def _method_not_allowed(self):
        self._json(405, {"ok": False, "error": "method tidak diizinkan"})

    do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _method_not_allowed


def _processor_factory(level):
    return lambda text: chat_payload(
        {"message": text, "mode": "otomatis", "reasoning_level": level,
         "jalur": "lokal" if level == "lokal" else "finishing"})


_SCHEDULER_STARTED = False


def _print_lan_urls(server, token, judul="HP (Wi-Fi sama)"):
    for ip in lan_addresses() or ["<IP-LAN-PC>"]:
        print("%s: http://%s:%d/?token=%s"
              % (judul, ip, server.server_address[1], token), flush=True)


def _schedule_lan_rotation(server):
    """Rotasi otomatis saat TTL habis; URL baru tercetak di konsol PC."""
    manager = server.lan_token_manager
    delay = max(1.0, manager.seconds_until_expiry())

    def _rotate():
        if getattr(server, "_lan_rotation_stopped", False):
            return
        new_token = manager.rotate()
        _print_lan_urls(server, new_token, "Token LAN dirotasi otomatis")
        print("Token lama sah %d detik lagi (grace); jangan bagikan "
              "URL bertoken." % int(manager.grace_seconds), flush=True)
        _schedule_lan_rotation(server)

    timer = threading.Timer(delay, _rotate)
    timer.daemon = True
    timer.start()
    server._lan_rotation_timer = timer


def make_server(port=DEFAULT_PORT, host=HOST, lan_token=None,
                lan_token_manager=None, lan_ttl_seconds=None,
                lan_grace_seconds=None):
    if host not in (HOST, "0.0.0.0"):
        raise ValueError("bind hanya 127.0.0.1, atau 0.0.0.0 mode LAN "
                         "opt-in ber-token")
    if host == "0.0.0.0" and lan_token_manager is None \
            and not (lan_token and len(lan_token) >= 16):
        raise ValueError("mode LAN wajib token akses >= 16 karakter")
    if not isinstance(port, int) or isinstance(port, bool) or not (0 <= port <= 65535):
        raise ValueError("port tidak valid")
    workers_mod.recover_on_startup()
    global _SCHEDULER_STARTED
    if not _SCHEDULER_STARTED and os.environ.get("WEBAPP_SCHEDULER") != "0":
        schedules_mod.start_scheduler(_processor_factory)
        _SCHEDULER_STARTED = True
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    server.lan_token_manager = None
    server.lan_token = None
    if host == "0.0.0.0":
        manager = lan_token_manager or LanTokenManager(
            ttl_seconds=(lan_ttl_seconds if lan_ttl_seconds is not None
                         else float(os.environ.get(
                             "WEBAPP_LAN_TTL_SECONDS", "14400"))),
            grace_seconds=(lan_grace_seconds
                           if lan_grace_seconds is not None
                           else float(os.environ.get(
                               "WEBAPP_LAN_GRACE_SECONDS", "300"))))
        if lan_token:
            manager.adopt(lan_token)
        elif manager.seconds_until_expiry() <= 0:
            manager.issue()
        server.lan_token_manager = manager
        if os.environ.get("WEBAPP_LAN_AUTO_ROTATE", "1") != "0":
            _schedule_lan_rotation(server)
    return server


def lan_addresses():
    """Alamat IPv4 LAN mesin ini (untuk URL HP), tanpa jaringan keluar."""
    found = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None,
                                       socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127.") and ip not in found:
                found.append(ip)
    except OSError:
        pass
    return found


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Aplikasi web lokal RusaAi + Verity + Zero-Cost Studio (127.0.0.1 saja)")
    parser.add_argument("--port", type=int,
                        default=int(os.environ.get("WEBAPP_PORT", DEFAULT_PORT)))
    parser.add_argument("--no-browser", action="store_true",
                        help="jangan buka browser otomatis")
    parser.add_argument("--lan", action="store_true",
                        help="izinkan HP di Wi-Fi yang sama (token wajib)")
    args = parser.parse_args(argv)
    lan = args.lan or os.environ.get("WEBAPP_LAN") == "1"
    if lan:
        manager = LanTokenManager(
            ttl_seconds=float(os.environ.get(
                "WEBAPP_LAN_TTL_SECONDS", "14400")),
            grace_seconds=float(os.environ.get(
                "WEBAPP_LAN_GRACE_SECONDS", "300")))
        env_token = os.environ.get("WEBAPP_LAN_TOKEN", "").strip()
        token = manager.adopt(env_token) if env_token else manager.issue()
        server = make_server(port=args.port, host="0.0.0.0",
                             lan_token_manager=manager)
    else:
        server = make_server(port=args.port)
    url = "http://%s:%d/" % (HOST, server.server_address[1])
    print("Aplikasi berjalan di %s (Ctrl+C untuk berhenti)" % url, flush=True)
    if lan:
        _print_lan_urls(server, token)
        print("Jangan bagikan URL bertoken itu; token kedaluwarsa "
              "dalam %d detik lalu berotasi otomatis (URL baru "
              "tercetak di sini, token lama sah selama grace %d detik)."
              % (int(manager.ttl_seconds), int(manager.grace_seconds)),
              flush=True)
    if not args.no_browser:
        try:
            import webbrowser
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nBerhenti.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
