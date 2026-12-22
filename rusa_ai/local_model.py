"""Resource-guarded, process-isolated CPU-only GGUF runtime.

The parent owns policy/timeouts; the child owns llama.cpp native allocations.
A timed-out or memory-pressured child can be terminated without leaving a
native inference thread running in the application process.
"""
from __future__ import annotations
import hashlib, json, multiprocessing as mp, os, struct, time
from pathlib import Path
from typing import Any

MIB = 1024 * 1024
GGUF_MAGIC = b"GGUF"

class LocalModelError(RuntimeError):
    pass


def _read_kv(path: Path) -> dict[str, int]:
    """Return Linux memory/swap counters; fail closed if MemAvailable is absent."""
    values: dict[str, int] = {}
    try:
        for line in Path('/proc/meminfo').read_text().splitlines():
            key, raw = line.split(':', 1)
            if key in {'MemAvailable', 'SwapTotal', 'SwapFree'}:
                values[key] = int(raw.strip().split()[0]) * 1024
    except (OSError, ValueError, IndexError) as exc:
        raise LocalModelError(f'Tidak dapat membaca /proc/meminfo: {exc}') from exc
    if 'MemAvailable' not in values:
        raise LocalModelError('MemAvailable tidak tersedia; admission dihentikan (fail-closed).')
    # cgroup v2 effective headroom
    try:
        limit = int(Path('/sys/fs/cgroup/memory.max').read_text().strip())
        current = int(Path('/sys/fs/cgroup/memory.current').read_text().strip())
        if limit < (1 << 60):
            values['MemAvailable'] = min(values['MemAvailable'], max(0, limit-current))
    except (OSError, ValueError):
        pass
    return values


def available_memory_bytes() -> int:
    return _read_kv(Path('/proc/meminfo'))['MemAvailable']


def _psi_full_avg10() -> float:
    try:
        for line in Path('/proc/pressure/memory').read_text().splitlines():
            if line.startswith('full '):
                return float(next(x.split('=')[1] for x in line.split() if x.startswith('avg10=')))
    except (OSError, ValueError, StopIteration):
        return 0.0
    return 0.0


def _validate_gguf(path: Path, expected_sha256: str = '') -> tuple[int, str]:
    if not path.is_file():
        raise LocalModelError(f'Model GGUF tidak ditemukan: {path}')
    size = path.stat().st_size
    if size < 1024:
        raise LocalModelError(f'File model terlalu kecil/tidak valid: {path} ({size} byte).')
    with path.open('rb') as f:
        if f.read(4) != GGUF_MAGIC:
            raise LocalModelError(f'Header bukan GGUF (magic GGUF tidak ditemukan): {path.name}')
        version_raw = f.read(4)
    if len(version_raw) != 4:
        raise LocalModelError(f'Header GGUF terpotong: {path.name}')
    version = struct.unpack('<I', version_raw)[0]
    if version not in (2, 3):
        raise LocalModelError(f'Versi GGUF tidak didukung/invalid: {version} pada {path.name}')
    digest = ''
    if expected_sha256:
        h = hashlib.sha256()
        with path.open('rb') as f:
            for chunk in iter(lambda: f.read(4 * MIB), b''):
                h.update(chunk)
        digest = h.hexdigest()
        if digest.lower() != expected_sha256.lower():
            raise LocalModelError(f'SHA-256 model tidak cocok: {path.name}; file korup/salah sumber.')
    return size, digest


def _worker(conn, model_path: str, context: int, threads: int, batch: int):
    model = None
    try:
        from llama_cpp import Llama
        model = Llama(model_path=model_path, n_ctx=context, n_threads=threads,
                      n_batch=batch, n_gpu_layers=0, use_mmap=True,
                      use_mlock=False, verbose=False, chat_format='chatml')
        conn.send({'kind': 'ready', 'ok': True})
        while True:
            msg = conn.recv()
            if msg.get('op') == 'stop':
                break
            if msg.get('op') != 'generate':
                conn.send({'kind': 'error', 'error': 'Operasi worker tidak dikenal.'}); continue
            try:
                t0 = time.monotonic()
                response = model.create_chat_completion(
                    messages=[{'role': 'user', 'content': msg['prompt']}],
                    max_tokens=msg['max_tokens'], temperature=msg['temperature'])
                elapsed = max(0.001, time.monotonic()-t0)
                content = response['choices'][0]['message']['content']
                usage = response.get('usage', {}) if isinstance(response, dict) else {}
                completion = int(usage.get('completion_tokens', 0) or 0)
                conn.send({'kind': 'result', 'text': str(content or '').strip(),
                           'elapsed_sec': elapsed, 'completion_tokens': completion,
                           'tokens_per_sec': completion/elapsed if completion else None})
            except Exception as exc:
                conn.send({'kind': 'error', 'error': f'{type(exc).__name__}: {exc}'})
    except BaseException as exc:
        try: conn.send({'kind': 'fatal', 'error': f'{type(exc).__name__}: {exc}'})
        except Exception: pass
    finally:
        try: conn.close()
        except Exception: pass
        # Process exit releases native allocations; do not depend on Python GC.


class LocalGGUFModel:
    def __init__(self, model_path: str | None = None, *, context=2048, threads=2,
                 batch=64, reserve_mb=2304, kv_cache_mb=384, runtime_overhead_mb=512,
                 max_model_mb=2300, load_timeout_sec=180, inference_timeout_sec=120,
                 swap_growth_limit_mb=128, expected_sha256='', fallback_paths=None,
                 worker_target=None):
        self.model_path = Path(model_path or os.getenv('RUSA_MODEL_PATH', 'models/qwen2.5-1.5b-instruct-q4_k_m.gguf')).expanduser()
        self.context, self.threads, self.batch = int(context), int(threads), int(batch)
        self.reserve_mb, self.kv_cache_mb = int(reserve_mb), int(kv_cache_mb)
        self.runtime_overhead_mb, self.max_model_mb = int(runtime_overhead_mb), int(max_model_mb)
        self.load_timeout_sec, self.inference_timeout_sec = float(load_timeout_sec), float(inference_timeout_sec)
        self.swap_growth_limit_mb = int(swap_growth_limit_mb)
        self.expected_sha256 = expected_sha256 or os.getenv('RUSA_MODEL_SHA256', '')
        env_fallback = os.getenv('RUSA_FALLBACK_MODEL_PATH', '').strip()
        self.fallback_paths = [Path(p).expanduser() for p in (fallback_paths or ([env_fallback] if env_fallback else []))]
        self.worker_target = worker_target or _worker
        self._proc = self._conn = None
        self.active_model_path = None
        self._failure_reason = None
        self._validate_config()

    def _validate_config(self):
        if not 512 <= self.context <= 2048:
            raise LocalModelError('RUSA_CONTEXT harus 512..2048 untuk profil RAM 8GB.')
        if not 1 <= self.threads <= 4:
            raise LocalModelError('RUSA_THREADS harus 1..4; default 2 untuk i5 Gen 6.')
        if not 32 <= self.batch <= 64:
            raise LocalModelError('RUSA_BATCH harus 32..64 untuk profil RAM 8GB.')
        if self.reserve_mb < 1536 or self.kv_cache_mb < 128 or self.runtime_overhead_mb < 256:
            raise LocalModelError('Anggaran minimum profil 8GB: reserve>=1536, KV>=128, runtime>=256 MiB.')
        if not 30 <= self.inference_timeout_sec <= 600 or not 30 <= self.load_timeout_sec <= 600:
            raise LocalModelError('Timeout harus 30..600 detik.')
        if not 512 <= self.max_model_mb <= 2300:
            raise LocalModelError('Batas model harus 512..2300 MiB.')

    def _admit(self, path: Path, size: int):
        mem = _read_kv(path)
        # Conservative estimate: mapped weights + KV cache + runtime/batch overhead + OS reserve.
        estimated = size + (self.kv_cache_mb + self.runtime_overhead_mb + self.reserve_mb) * MIB
        available = mem['MemAvailable']
        if available < estimated:
            raise LocalModelError(f'RAM admission DENY: tersedia {available/MIB:.0f} MiB; estimasi konservatif {estimated/MIB:.0f} MiB '
                                  f'(GGUF {size/MIB:.0f} + KV {self.kv_cache_mb} + runtime {self.runtime_overhead_mb} + reserve {self.reserve_mb} MiB).')
        swap_total, swap_free = mem.get('SwapTotal', 0), mem.get('SwapFree', 0)
        if swap_total and (swap_total-swap_free) > 512*MIB:
            raise LocalModelError('RAM admission DENY: swap sudah terpakai >512 MiB; stabilkan sistem sebelum load model.')
        if _psi_full_avg10() >= 5.0:
            raise LocalModelError('RAM admission DENY: memory PSI full avg10 >=5%; sistem sedang mengalami tekanan memori.')

    def _start(self, path: Path):
        expected = self.expected_sha256 if path == self.model_path else os.getenv('RUSA_FALLBACK_MODEL_SHA256', '')
        size, _ = _validate_gguf(path, expected)
        if size > self.max_model_mb*MIB:
            raise LocalModelError(f'Ukuran GGUF {size/MIB:.0f} MiB melewati batas {self.max_model_mb} MiB.')
        self._admit(path, size)
        parent, child = mp.get_context('spawn').Pipe()
        proc = mp.get_context('spawn').Process(target=self.worker_target,
            args=(child, str(path), self.context, self.threads, self.batch), daemon=True)
        started = time.monotonic()
        try:
            proc.start(); child.close()
        except Exception as exc:
            try: child.close(); parent.close()
            except Exception: pass
            raise LocalModelError(f'Gagal memulai worker proses: {type(exc).__name__}: {exc}') from exc
        load_deadline = time.monotonic() + self.load_timeout_sec
        initial_swap_free = _read_kv(path).get('SwapFree', 0)
        while time.monotonic() < load_deadline and not parent.poll(0.25):
            current = _read_kv(path)
            if current['MemAvailable'] < self.reserve_mb * MIB:
                proc.terminate(); proc.join(5); parent.close()
                raise LocalModelError('Load dihentikan: RAM tersedia turun di bawah reserve selama pemuatan.')
            if initial_swap_free-current.get('SwapFree', initial_swap_free) > self.swap_growth_limit_mb*MIB:
                proc.terminate(); proc.join(5); parent.close()
                raise LocalModelError('Load dihentikan: pertumbuhan swap melewati batas.')
            if _psi_full_avg10() >= 10.0:
                proc.terminate(); proc.join(5); parent.close()
                raise LocalModelError('Load dihentikan: memory PSI full avg10 >=10%.')
        if not parent.poll(0):
            proc.terminate(); proc.join(5); parent.close()
            raise LocalModelError(f'Load timeout setelah {self.load_timeout_sec:.0f}s; worker dihentikan.')
        try:
            msg = parent.recv()
        except EOFError as exc:
            proc.join(2); parent.close()
            raise LocalModelError('Worker berhenti sebelum mengirim status load (crash/OOM/native build).') from exc
        if msg.get('kind') != 'ready' or not msg.get('ok'):
            proc.terminate(); proc.join(5); parent.close()
            raise LocalModelError('Worker gagal memuat model: ' + msg.get('error', str(msg)))
        self._proc, self._conn, self.active_model_path = proc, parent, path
        self.load_seconds = time.monotonic()-started
        self._swap_baseline = _read_kv(path).get('SwapFree', 0)

    def _load(self):
        if self._failure_reason:
            raise LocalModelError('Runtime dinonaktifkan setelah kegagalan sebelumnya; buat instance baru setelah memeriksa RAM/model. ' + self._failure_reason)
        if self._proc and self._proc.is_alive(): return
        candidates = [self.model_path] + [p for p in self.fallback_paths if p != self.model_path]
        errors = []
        for p in candidates:
            try:
                self._start(p); return
            except LocalModelError as exc:
                errors.append(f'{p}: {exc}')
        self._failure_reason = ' || '.join(errors)
        raise LocalModelError('Tidak ada kandidat GGUF yang lolos: ' + self._failure_reason)

    def preflight(self):
        self._load()
        return {'model_path': str(self.active_model_path), 'context': self.context,
                'threads': self.threads, 'batch': self.batch, 'gpu_layers': 0,
                'load_seconds': round(self.load_seconds, 2)}

    def _kill_worker(self, reason):
        self._failure_reason = reason
        if self._proc:
            if self._proc.is_alive(): self._proc.terminate(); self._proc.join(5)
            if self._proc.is_alive() and hasattr(self._proc, 'kill'):
                self._proc.kill(); self._proc.join(2)
        if self._conn:
            try: self._conn.close()
            except Exception: pass
        self._proc = self._conn = None
        raise LocalModelError(reason)

    def generate(self, prompt: str, *, max_tokens=256, temperature=0.1):
        if not isinstance(prompt, str) or not prompt.strip(): raise LocalModelError('Prompt kosong.')
        self._load()
        self._conn.send({'op':'generate','prompt':prompt[:12000],
                         'max_tokens':max(16,min(int(max_tokens),384)),
                         'temperature':max(0.0,min(float(temperature),0.7))})
        deadline = time.monotonic()+self.inference_timeout_sec
        while time.monotonic() < deadline:
            if not self._proc.is_alive(): self._kill_worker('Worker inference mati mendadak (kemungkinan crash/OOM).')
            if self._conn.poll(0.25):
                try: msg = self._conn.recv()
                except EOFError: self._kill_worker('Worker inference menutup pipe mendadak (crash/OOM).')
                if msg.get('kind') == 'result':
                    self.last_metrics = {k:msg.get(k) for k in ('elapsed_sec','completion_tokens','tokens_per_sec')}
                    return msg.get('text','')
                self._kill_worker('Inference gagal: '+msg.get('error','unknown'))
            mem = _read_kv(self.active_model_path)
            if mem['MemAvailable'] < self.reserve_mb*MIB:
                self._kill_worker('Worker dihentikan: RAM tersedia turun di bawah reserve selama inference.')
            swap_free = mem.get('SwapFree', self._swap_baseline)
            if self._swap_baseline-swap_free > self.swap_growth_limit_mb*MIB:
                self._kill_worker('Worker dihentikan: pertumbuhan penggunaan swap melewati batas.')
            if _psi_full_avg10() >= 10.0:
                self._kill_worker('Worker dihentikan: memory PSI full avg10 >=10%.')
        self._kill_worker(f'Inference timeout {self.inference_timeout_sec:.0f}s; proses native dihentikan.')

    def close(self):
        if self._proc and self._proc.is_alive():
            try: self._conn.send({'op':'stop'})
            except Exception: pass
            self._proc.join(5)
            if self._proc.is_alive(): self._proc.terminate(); self._proc.join(3)
        if self._conn:
            try: self._conn.close()
            except Exception: pass
        self._proc = self._conn = None

    def __enter__(self): self.preflight(); return self
    def __exit__(self, *_): self.close()
