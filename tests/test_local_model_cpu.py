import hashlib, os, time
import pytest
from rusa_ai import local_model as lm
from rusa_ai.local_model import LocalGGUFModel, LocalModelError, MIB

def make_gguf(path, size=4096):
    path.write_bytes(b'GGUF'+(3).to_bytes(4,'little')+b'X'*(size-8)); return path

def good_mem(*_): return {'MemAvailable': 6000*MIB, 'SwapTotal': 2048*MIB, 'SwapFree': 2048*MIB}
def no_psi(): return 0.0

def test_gguf_magic_version_and_checksum(tmp_path):
    p=make_gguf(tmp_path/'good.gguf')
    size,digest=lm._validate_gguf(p)
    assert size==4096 and digest==''
    assert lm._validate_gguf(p,hashlib.sha256(p.read_bytes()).hexdigest())[0]==4096
    with pytest.raises(LocalModelError,match='magic'):
        bad=tmp_path/'bad.gguf'; bad.write_bytes(b'NOPE'+b'0'*1024); lm._validate_gguf(bad)
    with pytest.raises(LocalModelError,match='SHA-256'):
        lm._validate_gguf(p,'0'*64)

def test_ram_estimate_includes_kv_runtime_and_reserve(tmp_path,monkeypatch):
    p=make_gguf(tmp_path/'m.gguf')
    monkeypatch.setattr(lm,'_read_kv',lambda *_:{'MemAvailable':2500*MIB,'SwapTotal':0,'SwapFree':0})
    monkeypatch.setattr(lm,'_psi_full_avg10',no_psi)
    model=LocalGGUFModel(str(p),reserve_mb=2304,kv_cache_mb=384,runtime_overhead_mb=512)
    with pytest.raises(LocalModelError,match='estimasi konservatif'): model._admit(p,p.stat().st_size)

def test_swap_pressure_blocks_load(tmp_path,monkeypatch):
    p=make_gguf(tmp_path/'m.gguf')
    monkeypatch.setattr(lm,'_read_kv',lambda *_:{'MemAvailable':7000*MIB,'SwapTotal':4096*MIB,'SwapFree':3000*MIB})
    with pytest.raises(LocalModelError,match='swap sudah terpakai'): LocalGGUFModel(str(p))._admit(p,p.stat().st_size)

def test_psi_pressure_blocks_load(tmp_path,monkeypatch):
    p=make_gguf(tmp_path/'m.gguf'); monkeypatch.setattr(lm,'_read_kv',good_mem); monkeypatch.setattr(lm,'_psi_full_avg10',lambda:7.0)
    with pytest.raises(LocalModelError,match='PSI'): LocalGGUFModel(str(p))._admit(p,p.stat().st_size)

def test_invalid_cpu_profile_rejected_not_silently_clamped():
    with pytest.raises(LocalModelError,match='RUSA_THREADS'): LocalGGUFModel(threads=8)
    with pytest.raises(LocalModelError,match='RUSA_BATCH'): LocalGGUFModel(batch=128)
    with pytest.raises(LocalModelError,match='RUSA_CONTEXT'): LocalGGUFModel(context=4096)

def test_fallback_rejects_bad_primary_and_uses_valid_fallback(tmp_path,monkeypatch):
    primary=tmp_path/'bad.gguf'; primary.write_bytes(b'not a gguf'+b'x'*2048)
    fallback=make_gguf(tmp_path/'fallback.gguf')
    monkeypatch.setenv('RUSA_FALLBACK_MODEL_PATH',str(fallback))
    monkeypatch.setattr(lm,'_read_kv',good_mem); monkeypatch.setattr(lm,'_psi_full_avg10',no_psi)
    # Only candidate validation/admission is tested here; no native runtime is claimed.
    model=LocalGGUFModel(str(primary),worker_target=ready_worker)
    model.preflight()
    assert model.active_model_path == fallback
    model.close()

def test_worker_timeout_is_killed(tmp_path,monkeypatch):
    p=make_gguf(tmp_path/'m.gguf')
    monkeypatch.setattr(lm,'_read_kv',good_mem); monkeypatch.setattr(lm,'_psi_full_avg10',no_psi)
    model=LocalGGUFModel(str(p),load_timeout_sec=30,inference_timeout_sec=30,worker_target=hang_load_worker)
    model.load_timeout_sec=0.2
    with pytest.raises(LocalModelError,match='Load timeout'):
        model.preflight()

def hang_load_worker(conn,*_):
    time.sleep(5)

def slow_worker(conn,*_):
    conn.send({'kind':'ready','ok':True})
    time.sleep(5)

def ready_worker(conn,*_):
    conn.send({'kind':'ready','ok':True})
    while True:
        msg=conn.recv()
        if msg.get('op')=='stop': return
        conn.send({'kind':'result','text':'ok','elapsed_sec':0.1,'completion_tokens':2,'tokens_per_sec':20})

def test_process_isolated_generation_and_close(tmp_path,monkeypatch):
    p=make_gguf(tmp_path/'m.gguf')
    monkeypatch.setattr(lm,'_read_kv',good_mem); monkeypatch.setattr(lm,'_psi_full_avg10',no_psi)
    model=LocalGGUFModel(str(p),worker_target=ready_worker)
    assert model.generate('hello')=='ok'
    assert model.last_metrics['tokens_per_sec']==20
    model.close(); assert model._proc is None


def test_inference_timeout_terminates_native_worker(tmp_path,monkeypatch):
    p=make_gguf(tmp_path/'m.gguf')
    monkeypatch.setattr(lm,'_read_kv',good_mem); monkeypatch.setattr(lm,'_psi_full_avg10',no_psi)
    model=LocalGGUFModel(str(p),worker_target=slow_worker)
    model.preflight(); model.inference_timeout_sec=0.2
    with pytest.raises(LocalModelError,match='Inference timeout'):
        model.generate('hang')
    assert model._proc is None

def test_memory_budgets_cannot_be_disabled():
    with pytest.raises(LocalModelError,match='Anggaran minimum'):
        LocalGGUFModel(reserve_mb=0)

def test_failed_worker_is_not_reloaded_repeatedly(tmp_path,monkeypatch):
    p=make_gguf(tmp_path/'m.gguf')
    monkeypatch.setattr(lm,'_read_kv',good_mem); monkeypatch.setattr(lm,'_psi_full_avg10',no_psi)
    model=LocalGGUFModel(str(p),worker_target=slow_worker)
    model.preflight(); model.inference_timeout_sec=0.2
    with pytest.raises(LocalModelError,match='Inference timeout'):
        model.generate('hang')
    with pytest.raises(LocalModelError,match='dinonaktifkan setelah kegagalan'):
        model.generate('retry otomatis tidak boleh')
