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
    """Actual SSE client/server against temporary synthetic workspace,
    without pre-existing VPS, user files, or network identity."""
    import asyncio, socket, subprocess, tempfile, time
    from pathlib import Path
    from rusa_ai.verity_client import VerityClient
    repo=Path(__file__).resolve().parents[1]
    async def main(port, data):
        c = VerityClient(f"http://127.0.0.1:{port}/sse",environ={})
        await c.connect()
        try:
            names = [t.name if hasattr(t, "name") else str(t) for t in await c.list_tools()]
            assert "verity_hash" in names and "recent_files" in names, names
            h = await c.call("verity_hash", {"rel_path": "rusa-ai/README.md"})
            assert h.get("exists") and len(h.get("sha256", "")) == 64, h
            assert h["sha256"] == hashlib.sha256(data).hexdigest()
            r = await c.call("recent_files", {"rel_path": "rusa-ai", "limit": 3})
            assert r.get("count") == 1, r
        finally:
            await c.close()
    with tempfile.TemporaryDirectory(prefix="rusa-verity-qc-") as td:
        root=Path(td);(root/"rusa-ai").mkdir()
        data=b"synthetic verity integration check"
        (root/"rusa-ai"/"README.md").write_bytes(data)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        env={"PATH":os.environ.get("PATH",""),"HOME":td,"PYTHONPATH":str(repo),
             "RUSA_WORKSPACE":td,"RUSA_PROJECT":str(root/"rusa-ai"),"VERITY_PORT":str(port)}
        with (root/"server.log").open("wb") as log:
            proc=subprocess.Popen([sys.executable,"-m","verity_mcp.server","sse"],cwd=repo,env=env,stdout=log,stderr=subprocess.STDOUT)
            try:
                deadline=time.monotonic()+15
                while time.monotonic()<deadline:
                    if proc.poll() is not None:
                        raise AssertionError("Verity fixture exited before readiness")
                    try:
                        with socket.create_connection(("127.0.0.1",port),timeout=.5):break
                    except OSError:time.sleep(.1)
                else:raise AssertionError("Verity fixture was not ready")
                asyncio.run(main(port,data))
            finally:
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=5)
def test_doctor_offline():
    r = diagnose(verity_port=1)
    names = {c["name"] for c in r["checks"]}
    assert {"python", "dep_mcp", "workspace", "verity_port", "audit_chain"} <= names
    assert all(isinstance(c["ok"], bool) for c in r["checks"])
