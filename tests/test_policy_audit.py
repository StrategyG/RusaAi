# Tes pola policy/audit RusaAi MVP 0.1 (offline, tanpa server).
import json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from rusa_ai.policy import PolicyEngine, ALLOW, DENY
from rusa_ai.audit import AuditLog

def test_policy_allow_readonly():
    p = PolicyEngine()
    d = p.evaluate("verify_file", {"rel_path": "rusa-ai/README.md"})
    assert d["decision"] == ALLOW

def test_policy_deny_unknown_tool():
    p = PolicyEngine()
    d = p.evaluate("shell_exec", {"command": "ls"})
    assert d["decision"] == DENY and d["rule_id"] == "POL-DENY-TOOL"

def test_policy_deny_secret_and_escape():
    p = PolicyEngine()
    assert p.evaluate("verify_file", {"rel_path": "rusa-ai/.env"})["decision"] == DENY
    assert p.evaluate("workspace_scan", {"rel_path": "../../etc"})["decision"] == DENY

def test_audit_hash_chain(tmp_path):
    a = AuditLog(str(tmp_path / "audit.jsonl"))
    a.record("tool_call", tool="verity_health", decision=ALLOW, rule_id="POL-ALLOW-READONLY", args={})
    a.record("tool_result", tool="verity_health", decision=ALLOW, rule_id="POL-ALLOW-READONLY", result={"status": "ok"})
    v = a.verify_chain()
    assert v["ok"] and v["entries"] == 2
    path = str(tmp_path / "audit.jsonl")
    lines = open(path).read().splitlines()
    e = json.loads(lines[0])
    e["decision"] = "DENY"
    lines[0] = json.dumps(e)
    open(path, "w").write("\n".join(lines) + "\n")
    assert a.verify_chain()["ok"] is False

def test_brain_guard_writes_audit():
    import asyncio
    from rusa_ai.brain import RusaBrain
    class Fake:
        async def connect(self): pass
        async def close(self): pass
        async def list_tools(self): return ["verity_health", "workspace_scan", "verify_file", "search_text", "project_structure"]
        async def call(self, name, args=None):
            return {"status": "ok", "exists": True, "total": 20, "hits": [1], "entries": [1, 2], "size": 10, "sha256_16": "x", "lines": 1}
    b = RusaBrain(client=Fake())
    b.audit = AuditLog(os.path.join(tempfile.mkdtemp(), "a.jsonl"))
    res = asyncio.run(b.run("tes guard"))
    assert res["audit"]["chain_ok"] is True and res["audit"]["entries"] >= 2
    assert res["policy"]["rules"]
