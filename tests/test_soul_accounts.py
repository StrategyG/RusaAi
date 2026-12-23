import os,sys,pytest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),".."))
from rusa_ai.accounts import AccountRegistry
from rusa_ai.redact import redact,mask_email
from rusa_ai.soul import load_soul,load_context,append_memory
def test_account_no_secret(tmp_path):
    r=AccountRegistry(str(tmp_path/"a.json"))
    out=r.register("utama","user@example.com","flow")
    assert out["password_stored"] is False and "user@" not in str(out)
    with pytest.raises(ValueError): r.register("x","a@b.com","flow",password="rahasia")
    with pytest.raises(ValueError): r.register("x","a@b.com","flow",token="abc")
    assert "rahasia" not in open(tmp_path/"a.json").read()
    assert r.list_masked()[0]["email_masked"]=="u***@example.com"
def test_redact():
    s=redact("mail user@example.com token=abc123 Bearer xyzxyzxyzxyz")
    assert "user@example" not in s and "abc123" not in s
def test_soul_configurable():
    s=load_soul(); assert s["name"]=="RusaAi" and "orchestrator" in s["role"]
    ctx=load_context(); assert "soul" in ctx
def test_memory_rejects_secret():
    with pytest.raises(ValueError): append_memory("password=hunter2")
