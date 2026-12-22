"""Bounded CPU-only GGUF adapter for low-memory RusaAi installations."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

MIB = 1024 * 1024


def available_memory_bytes() -> int:
    """Return the effective available memory, respecting Linux cgroup limits."""
    available = None
    try:
        for line in Path('/proc/meminfo').read_text().splitlines():
            if line.startswith('MemAvailable:'):
                available = int(line.split()[1]) * 1024
                break
    except (OSError, ValueError, IndexError):
        pass

    # cgroup v2; ignore the unlimited sentinel.
    try:
        limit = int(Path('/sys/fs/cgroup/memory.max').read_text().strip())
        current = int(Path('/sys/fs/cgroup/memory.current').read_text().strip())
        if limit < (1 << 60):
            cgroup_available = max(0, limit - current)
            available = cgroup_available if available is None else min(available, cgroup_available)
    except (OSError, ValueError):
        pass

    if available is None:
        try:
            import psutil  # optional
            available = int(psutil.virtual_memory().available)
        except ImportError as exc:
            raise RuntimeError('Tidak dapat membaca RAM tersedia. Pasang psutil atau gunakan Linux /proc/meminfo.') from exc
    return available


class LocalModelError(RuntimeError):
    """Actionable local model/runtime error."""


class LocalGGUFModel:
    """Lazy-loaded llama.cpp adapter. GPU offload is explicitly disabled."""

    def __init__(self, model_path: str | None = None, *, context: int = 2048,
                 threads: int = 4, batch: int = 128, reserve_mb: int = 2048,
                 max_model_mb: int = 2300, min_available_mb: int = 0,
                 model_factory=None):
        self.model_path = Path(model_path or os.getenv('RUSA_MODEL_PATH', 'models/qwen2.5-1.5b-instruct-q4_k_m.gguf')).expanduser()
        self.context = max(512, min(int(context), 4096))
        self.threads = max(1, min(int(threads), 4))
        self.batch = max(32, min(int(batch), 256))
        self.reserve_mb = max(1536, int(reserve_mb))
        self.max_model_mb = min(2300, max(512, int(max_model_mb)))
        self.min_available_mb = max(0, int(min_available_mb))
        self._factory = model_factory
        self._model = None

    def _load_candidate(self, path: Path):
        if not path.is_file():
            raise LocalModelError(f'Model GGUF tidak ditemukan: {path}')
        size_mb = path.stat().st_size / MIB
        if size_mb > self.max_model_mb:
            raise LocalModelError(
                f'Model {path.name} berukuran {size_mb:.0f} MiB, melewati batas {self.max_model_mb} MiB.'
            )
        available_mb = available_memory_bytes() / MIB
        required_mb = max(self.min_available_mb, size_mb + self.reserve_mb)
        if available_mb < required_mb:
            raise LocalModelError(
                f'RAM tersedia {available_mb:.0f} MiB; dibutuhkan sedikitnya {required_mb:.0f} MiB '
                f'untuk {path.name} (model {size_mb:.0f} MiB + cadangan {self.reserve_mb} MiB); inference dibatalkan untuk mencegah OOM.'
            )
        factory = self._factory
        if factory is None:
            try:
                from llama_cpp import Llama
            except ImportError as exc:
                raise LocalModelError(
                    'Runtime llama-cpp-python belum terpasang. Jalankan: '
                    'CMAKE_ARGS="-DGGML_NATIVE=ON" pip install -e ".[cpu]"'
                ) from exc
            factory = Llama
        try:
            return factory(
                model_path=str(path), n_ctx=self.context,
                n_threads=self.threads, n_batch=self.batch,
                n_gpu_layers=0, use_mmap=True, use_mlock=False,
                verbose=False,
            )
        except Exception as exc:
            raise LocalModelError(f'Gagal memuat {path.name} pada CPU: {exc}') from exc

    def _load(self):
        if self._model is not None:
            return self._model
        candidates = [self.model_path]
        fallback = os.getenv('RUSA_FALLBACK_MODEL_PATH', '').strip()
        if fallback:
            fallback_path = Path(fallback).expanduser()
            if fallback_path != self.model_path:
                candidates.append(fallback_path)
        errors = []
        for candidate in candidates:
            try:
                self._model = self._load_candidate(candidate)
                self.active_model_path = candidate
                return self._model
            except LocalModelError as exc:
                errors.append(str(exc))
        detail = ' | '.join(errors)
        if not fallback:
            detail += ' | Fallback belum dikonfigurasi; atur RUSA_FALLBACK_MODEL_PATH ke GGUF lebih kecil (mis. 0.5B Q4).'
        raise LocalModelError('Tidak ada model lokal yang dapat dimuat dengan aman. ' + detail)

    def preflight(self) -> dict[str, Any]:
        """Load/check model and RAM before opening the MCP connection."""
        self._load()
        return {"model_path": str(self.active_model_path), "context": self.context,
                "threads": self.threads, "batch": self.batch, "gpu_layers": 0}

    def generate(self, prompt: str, *, max_tokens: int = 384, temperature: float = 0.1) -> str:
        model = self._load()
        try:
            response: dict[str, Any] = model.create_chat_completion(
                messages=[{'role': 'user', 'content': prompt}],
                max_tokens=max(32, min(int(max_tokens), 512)),
                temperature=max(0.0, min(float(temperature), 0.7)),
            )
            return str(response['choices'][0]['message']['content']).strip()
        except Exception as exc:
            raise LocalModelError(f'Inference lokal gagal: {exc}') from exc
