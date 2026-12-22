import asyncio
import json
from rusa_ai.finisher import TaskFinisher
from rusa_ai.policy import PolicyEngine
from rusa_ai.audit import AuditLog

class FakeModel:
    def __init__(self): self.calls = 0
    def generate(self, prompt, **kwargs):
        self.calls += 1
        if self.calls == 1:
            return json.dumps({'steps': [{'id': 'health', 'tool': 'verity_health', 'args': {}, 'verify': 'status ok'}]})
        if self.calls == 2:
            return json.dumps({'passed': True, 'reason': 'status ok sesuai kriteria'})
        return 'Health lokal terverifikasi.'

class FakeClient:
    async def call(self, name, args): return {'status': 'ok'}


def test_finisher_plans_executes_verifies_and_summarizes(tmp_path):
    audit = AuditLog(str(tmp_path / 'audit.jsonl'))
    result = asyncio.run(TaskFinisher(FakeClient(), FakeModel(), PolicyEngine(), audit).run('cek server'))
    assert result['status'] == 'completed'
    assert result['steps'][0]['verified'] is True
    assert result['summary'] == 'Health lokal terverifikasi.'
    assert result['audit']['chain_ok'] is True


def test_finisher_rejects_unapproved_tool():
    class BadModel:
        def generate(self, prompt, **kwargs): return '{"steps":[{"tool":"shell_exec","args":{}}]}'
    try:
        asyncio.run(TaskFinisher(FakeClient(), BadModel(), PolicyEngine(), AuditLog('/tmp/rusa-test-audit.jsonl')).run('run shell'))
    except PermissionError:
        return
    assert False, 'tool tak diizinkan harus ditolak'


def test_finisher_stops_after_deterministic_verification_failure(tmp_path):
    class MissingFileClient:
        def __init__(self): self.calls = 0
        async def call(self, name, args):
            self.calls += 1
            return {'exists': False}
    class FileModel:
        def __init__(self): self.calls = 0
        def generate(self, prompt, **kwargs):
            self.calls += 1
            return json.dumps({'steps': [{'id':'file','tool':'verify_file','args':{'rel_path':'rusa-ai/not-there'},'verify':'file exists'}]}) if self.calls == 1 else 'partial'
    client=MissingFileClient(); model=FileModel()
    result=asyncio.run(TaskFinisher(client, model, PolicyEngine(), AuditLog(str(tmp_path/'x.jsonl'))).run('verify missing file'))
    assert result['status'] == 'partial_or_blocked'
    assert client.calls == 1
    assert result['steps'][0]['verified'] is False


def test_brain_policy_denial_message_is_actionable():
    from rusa_ai.brain import RusaBrain
    class Fake:
        async def call(self, name, args=None): return {}
    brain=RusaBrain(client=Fake())
    brain._install_guard()
    try:
        asyncio.run(brain.client.call('shell_exec', {'command':'ls'}))
    except PermissionError as exc:
        assert 'POL-DENY-TOOL' in str(exc)
        return
    assert False, 'tool di luar allowlist harus ditolak'
