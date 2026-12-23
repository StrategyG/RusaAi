import hashlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rusa_ai.policy import PolicyEngine
from rusa_ai.doctor import diagnose

def test_policy_p1p2_allow():
    pe = PolicyEngine()
    assert pe.evaluate("verity_hash", {"rel_path": "rusa-ai/README.md"})["decision"] == "ALLOW"
    assert pe.evaluate("recent_files", {})["decision"] == "ALLOW"

def test_policy_hash_secret_deny():
    pe = PolicyEngine()
    d = pe.evaluate("verity_hash", {"rel_path": "/root/vault/credentials.json"})
    assert d["decision"] == "DENY"

def test_verity_hash_dan_recent():
    import asyncio
    from rusa_ai.verity_client import VerityClient
    async def main():
        c = VerityClient()
        await c.connect()
        try:
            names = [t.name if hasattr(t, "name") else str(t) for t in await c.list_tools()]
            assert "verity_hash" in names and "recent_files" in names, names
            h = await c.call("verity_hash", {"rel_path": "rusa-ai/README.md"})
            assert h.get("exists") and len(h.get("sha256", "")) == 64, h
            data = open(os.path.join("/srv/vps_data/workspace", "rusa-ai/README.md"), "rb").read()
            assert h["sha256"] == hashlib.sha256(data).hexdigest()
            r = await c.call("recent_files", {"rel_path": "rusa-ai", "limit": 3})
            assert r.get("count", 99) <= 3, r
        finally:
            await c.close()
    asyncio.run(main())
def test_doctor_offline():
    r = diagnose(verity_port=1)
    names = {c["name"] for c in r["checks"]}
    assert {"python", "dep_mcp", "workspace", "verity_port", "audit_chain"} <= names
    assert all(isinstance(c["ok"], bool) for c in r["checks"])
