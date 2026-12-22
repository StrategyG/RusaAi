import pytest
from rusa_ai.local_model import LocalGGUFModel, LocalModelError, MIB

class FakeLlama:
    def __init__(self, **kwargs): self.kwargs = kwargs
    def create_chat_completion(self, **kwargs):
        return {'choices': [{'message': {'content': 'ok'}}]}


def test_cpu_model_load_is_explicitly_cpu_only(tmp_path, monkeypatch):
    p = tmp_path / 'tiny.gguf'; p.write_bytes(b'x' * 1024)
    monkeypatch.setattr('rusa_ai.local_model.available_memory_bytes', lambda: 5 * 1024 * MIB)
    model = LocalGGUFModel(str(p), model_factory=FakeLlama)
    assert model.generate('test') == 'ok'
    assert model._model.kwargs['n_gpu_layers'] == 0
    assert model._model.kwargs['n_ctx'] == 2048
    assert model._model.kwargs['n_threads'] <= 4


def test_missing_model_is_actionable(tmp_path):
    with pytest.raises(LocalModelError, match='tidak ditemukan'):
        LocalGGUFModel(str(tmp_path / 'missing.gguf'), model_factory=FakeLlama).generate('x')


def test_ram_guard_prevents_load(tmp_path, monkeypatch):
    p = tmp_path / 'model.gguf'; p.write_bytes(b'x' * (100 * 1024 * 1024))
    monkeypatch.setattr('rusa_ai.local_model.available_memory_bytes', lambda: 100 * MIB)
    with pytest.raises(LocalModelError, match='mencegah OOM'):
        LocalGGUFModel(str(p), model_factory=FakeLlama).generate('x')


def test_smaller_fallback_model_is_used_when_primary_missing(tmp_path, monkeypatch):
    fallback = tmp_path / 'fallback.gguf'; fallback.write_bytes(b'x' * 1024)
    monkeypatch.setenv('RUSA_FALLBACK_MODEL_PATH', str(fallback))
    monkeypatch.setattr('rusa_ai.local_model.available_memory_bytes', lambda: 5 * 1024 * MIB)
    model = LocalGGUFModel(str(tmp_path / 'primary-missing.gguf'), model_factory=FakeLlama)
    assert model.generate('test') == 'ok'
    assert model.active_model_path == fallback


def test_fallback_is_used_when_primary_fails_ram_admission(tmp_path, monkeypatch):
    primary = tmp_path / 'primary.gguf'; primary.write_bytes(b'x' * (100 * MIB))
    fallback = tmp_path / 'fallback.gguf'; fallback.write_bytes(b'x' * 1024)
    monkeypatch.setenv('RUSA_FALLBACK_MODEL_PATH', str(fallback))
    monkeypatch.setattr('rusa_ai.local_model.available_memory_bytes', lambda: 2100 * MIB)
    model = LocalGGUFModel(str(primary), model_factory=FakeLlama)
    assert model.generate('test') == 'ok'
    assert model.active_model_path == fallback


def test_model_file_hard_cap_cannot_be_overridden(tmp_path, monkeypatch):
    p = tmp_path / 'too-large.gguf'; p.write_bytes(b'x')
    monkeypatch.setattr('rusa_ai.local_model.available_memory_bytes', lambda: 10 * 1024 * MIB)
    model = LocalGGUFModel(str(p), max_model_mb=99999, model_factory=FakeLlama)
    assert model.max_model_mb == 2300
