import hashlib
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from rusa_ai import local_model as lm
from rusa_ai.local_model import LocalGGUFModel, LocalModelError, MIB


def make_gguf(path, size=4096):
    path.write_bytes(b'GGUF' + (3).to_bytes(4, 'little') + b'X' * (size - 8))
    return path


def good_mem(*_):
    return {'MemAvailable': 6000 * MIB, 'SwapTotal': 2048 * MIB, 'SwapFree': 2048 * MIB}


def no_psi():
    return 0.0


def hang_load_worker(conn, *_):
    time.sleep(5)


def slow_worker(conn, *_):
    conn.send({'kind': 'ready', 'ok': True})
    time.sleep(5)


def ready_worker(conn, *_):
    conn.send({'kind': 'ready', 'ok': True})
    while True:
        msg = conn.recv()
        if msg.get('op') == 'stop':
            return
        conn.send({'kind': 'result', 'text': 'ok', 'elapsed_sec': 0.1,
                   'completion_tokens': 2, 'tokens_per_sec': 20})


class LocalModelCpuTest(unittest.TestCase):
    def test_gguf_magic_version_and_checksum(self):
        with tempfile.TemporaryDirectory() as td:
            tmp_dir = Path(td)
            p = make_gguf(tmp_dir / 'good.gguf')
            size, digest = lm._validate_gguf(p)
            self.assertEqual(size, 4096)
            self.assertEqual(digest, '')
            self.assertEqual(
                lm._validate_gguf(p, hashlib.sha256(p.read_bytes()).hexdigest())[0], 4096)
            with self.assertRaisesRegex(LocalModelError, 'magic'):
                bad = tmp_dir / 'bad.gguf'
                bad.write_bytes(b'NOPE' + b'0' * 1024)
                lm._validate_gguf(bad)
            with self.assertRaisesRegex(LocalModelError, 'SHA-256'):
                lm._validate_gguf(p, '0' * 64)

    def test_ram_estimate_includes_kv_runtime_and_reserve(self):
        with tempfile.TemporaryDirectory() as td:
            p = make_gguf(Path(td) / 'm.gguf')
            with mock.patch.object(
                    lm, '_read_kv',
                    lambda *_: {'MemAvailable': 2500 * MIB, 'SwapTotal': 0, 'SwapFree': 0}), \
                    mock.patch.object(lm, '_psi_full_avg10', no_psi):
                model = LocalGGUFModel(str(p), reserve_mb=2304, kv_cache_mb=384,
                                       runtime_overhead_mb=512)
                with self.assertRaisesRegex(LocalModelError, 'estimasi konservatif'):
                    model._admit(p, p.stat().st_size)

    def test_swap_pressure_blocks_load(self):
        with tempfile.TemporaryDirectory() as td:
            p = make_gguf(Path(td) / 'm.gguf')
            with mock.patch.object(
                    lm, '_read_kv',
                    lambda *_: {'MemAvailable': 7000 * MIB, 'SwapTotal': 4096 * MIB,
                                'SwapFree': 3000 * MIB}):
                with self.assertRaisesRegex(LocalModelError, 'swap sudah terpakai'):
                    LocalGGUFModel(str(p))._admit(p, p.stat().st_size)

    def test_psi_pressure_blocks_load(self):
        with tempfile.TemporaryDirectory() as td:
            p = make_gguf(Path(td) / 'm.gguf')
            with mock.patch.object(lm, '_read_kv', good_mem), \
                    mock.patch.object(lm, '_psi_full_avg10', lambda: 7.0):
                with self.assertRaisesRegex(LocalModelError, 'PSI'):
                    LocalGGUFModel(str(p))._admit(p, p.stat().st_size)

    def test_invalid_cpu_profile_rejected_not_silently_clamped(self):
        with self.assertRaisesRegex(LocalModelError, 'RUSA_THREADS'):
            LocalGGUFModel(threads=8)
        with self.assertRaisesRegex(LocalModelError, 'RUSA_BATCH'):
            LocalGGUFModel(batch=128)
        with self.assertRaisesRegex(LocalModelError, 'RUSA_CONTEXT'):
            LocalGGUFModel(context=4096)

    def test_fallback_rejects_bad_primary_and_uses_valid_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            tmp_dir = Path(td)
            primary = tmp_dir / 'bad.gguf'
            primary.write_bytes(b'not a gguf' + b'x' * 2048)
            fallback = make_gguf(tmp_dir / 'fallback.gguf')
            with mock.patch.dict(os.environ, {'RUSA_FALLBACK_MODEL_PATH': str(fallback)}), \
                    mock.patch.object(lm, '_read_kv', good_mem), \
                    mock.patch.object(lm, '_psi_full_avg10', no_psi):
                # Only candidate validation/admission is tested here; no native
                # runtime is claimed.
                model = LocalGGUFModel(str(primary), worker_target=ready_worker)
                model.preflight()
                self.assertEqual(model.active_model_path, fallback)
                model.close()

    def test_worker_timeout_is_killed(self):
        with tempfile.TemporaryDirectory() as td:
            p = make_gguf(Path(td) / 'm.gguf')
            with mock.patch.object(lm, '_read_kv', good_mem), \
                    mock.patch.object(lm, '_psi_full_avg10', no_psi):
                model = LocalGGUFModel(str(p), load_timeout_sec=30,
                                       inference_timeout_sec=30,
                                       worker_target=hang_load_worker)
                model.load_timeout_sec = 0.2
                with self.assertRaisesRegex(LocalModelError, 'Load timeout'):
                    model.preflight()

    def test_process_isolated_generation_and_close(self):
        with tempfile.TemporaryDirectory() as td:
            p = make_gguf(Path(td) / 'm.gguf')
            with mock.patch.object(lm, '_read_kv', good_mem), \
                    mock.patch.object(lm, '_psi_full_avg10', no_psi):
                model = LocalGGUFModel(str(p), worker_target=ready_worker)
                self.assertEqual(model.generate('hello'), 'ok')
                self.assertEqual(model.last_metrics['tokens_per_sec'], 20)
                model.close()
                self.assertIsNone(model._proc)

    def test_inference_timeout_terminates_native_worker(self):
        with tempfile.TemporaryDirectory() as td:
            p = make_gguf(Path(td) / 'm.gguf')
            with mock.patch.object(lm, '_read_kv', good_mem), \
                    mock.patch.object(lm, '_psi_full_avg10', no_psi):
                model = LocalGGUFModel(str(p), worker_target=slow_worker)
                model.preflight()
                model.inference_timeout_sec = 0.2
                with self.assertRaisesRegex(LocalModelError, 'Inference timeout'):
                    model.generate('hang')
                self.assertIsNone(model._proc)

    def test_memory_budgets_cannot_be_disabled(self):
        with self.assertRaisesRegex(LocalModelError, 'Anggaran minimum'):
            LocalGGUFModel(reserve_mb=0)

    def test_failed_worker_is_not_reloaded_repeatedly(self):
        with tempfile.TemporaryDirectory() as td:
            p = make_gguf(Path(td) / 'm.gguf')
            with mock.patch.object(lm, '_read_kv', good_mem), \
                    mock.patch.object(lm, '_psi_full_avg10', no_psi):
                model = LocalGGUFModel(str(p), worker_target=slow_worker)
                model.preflight()
                model.inference_timeout_sec = 0.2
                with self.assertRaisesRegex(LocalModelError, 'Inference timeout'):
                    model.generate('hang')
                with self.assertRaisesRegex(LocalModelError,
                                            'dinonaktifkan setelah kegagalan'):
                    model.generate('retry otomatis tidak boleh')


if __name__ == '__main__':
    unittest.main()
