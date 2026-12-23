"""RusaAi doctor: diagnosis instalasi lokal (tanpa biaya, tanpa jaringan luar)."""
import os, socket, subprocess, sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_OPTIONAL = {"dep_mcp", "verity_port", "model_gguf", "git_head"}


def _check(name, ok, detail):
    return {"name": name, "ok": bool(ok), "detail": str(detail)[:200],
            "severity": "opsional" if name in _OPTIONAL else "inti"}

def diagnose(workspace=None, audit_path=None, model_path=None, verity_port=8100):
    ws = workspace or os.path.join(PROJECT_ROOT)
    checks = []
    checks.append(_check("python", sys.version_info >= (3, 10), "%s.%s" % sys.version_info[:2]))
    try:
        import mcp  # noqa: F401
        checks.append(_check("dep_mcp", True, "mcp terimpor"))
    except Exception as e:
        checks.append(_check("dep_mcp", False, repr(e)))
    checks.append(_check("workspace", os.path.isdir(ws), ws))
    s = socket.socket()
    s.settimeout(1.5)
    try:
        s.connect(("127.0.0.1", int(verity_port)))
        checks.append(_check("verity_port", True, "127.0.0.1:%s terbuka" % verity_port))
    except Exception as e:
        checks.append(_check("verity_port", False, "127.0.0.1:%s tidak terjangkau (%s)" % (verity_port, type(e).__name__)))
    finally:
        s.close()
    mp = model_path or os.environ.get("RUSA_MODEL_PATH") or "/srv/vps_data/models/qwen2.5-1.5b-instruct-q4_k_m.gguf"
    if not os.path.isabs(mp):
        mp = os.path.join(ws, mp)
    if os.path.isfile(mp):
        checks.append(_check("model_gguf", True, "%s (%d byte)" % (mp, os.path.getsize(mp))))
    else:
        checks.append(_check("model_gguf", False, "tidak ditemukan: " + mp))
    ap = audit_path or os.path.join(ws, "audit", "audit.jsonl")
    if os.path.isfile(ap):
        try:
            from rusa_ai.audit import AuditLog
            v = AuditLog(ap).verify_chain()
            checks.append(_check("audit_chain", bool(v.get("ok")), "entries=%s broken=%s" % (v.get("entries"), v.get("broken_seq"))))
        except Exception as e:
            checks.append(_check("audit_chain", False, repr(e)))
    else:
        checks.append(_check("audit_chain", True, "belum ada audit log (baru)"))
    try:
        h = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ws, capture_output=True, text=True, timeout=5)
        checks.append(_check("git_head", h.returncode == 0, (h.stdout or h.stderr).strip()))
    except Exception as e:
        checks.append(_check("git_head", False, repr(e)))
    core = [c for c in checks if c["severity"] == "inti"]
    return {"workspace": ws, "checks": checks,
            "ok": all(c["ok"] for c in checks),
            "core_ok": all(c["ok"] for c in core),
            "optional_missing": [c["name"] for c in checks
                                 if c["severity"] == "opsional"
                                 and not c["ok"]]}

def main():
    r = diagnose()
    for c in r["checks"]:
        print("[%s] %s: %s" % ("PASS" if c["ok"] else "FAIL", c["name"], c["detail"]))
    print("DOCTOR_OK" if r["ok"] else "DOCTOR_FAIL")
    return 0 if r["ok"] else 1

if __name__ == '__main__':
    sys.exit(main())
