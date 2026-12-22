import json, pytest
from rusa_ai.audit import AuditLog, AuditIntegrityError

def test_chain_verifies_and_detects_tamper(tmp_path):
    p=tmp_path/'audit.jsonl'; a=AuditLog(str(p)); a.record('start'); a.record('done')
    assert a.verify_chain()['ok'] is True
    rows=p.read_text().splitlines(); e=json.loads(rows[0]); e['event']='rewritten'; rows[0]=json.dumps(e)
    p.write_text('\n'.join(rows)+'\n')
    assert a.verify_chain()['ok'] is False
    with pytest.raises(AuditIntegrityError): a.record('after-tamper')
