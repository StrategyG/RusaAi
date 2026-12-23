# Modul hasil tugas coding Gemini Neon (23 Des 2026), diperiksa + dites Muse
# sebelum integrasi. Lihat docs/ANALISIS-GEMINI-NEON-RUSAAI-2026-12-24.md.
from __future__ import annotations

import errno
import hmac
import json
import os
import secrets
import time
from pathlib import Path
from types import TracebackType
from typing import Literal

_INITIAL_POLL_DELAY = 0.01
_MAX_POLL_DELAY = 0.25
_BACKOFF_FACTOR = 1.5
_MAX_LOCK_READ_BYTES = 4096
_HARD_STALE_MULTIPLIER = 4.0


class FileLockTimeout(TimeoutError):
    """Dilempar ketika kunci file tidak berhasil diperoleh dalam batas timeout."""


def is_pid_alive(pid: int) -> bool | None:
    """Mengembalikan True jika PID hidup, False jika terbukti mati, None jika tak pasti."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return None

    if os.name == "nt":
        return _is_pid_alive_windows(pid)

    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError as exc:
        if exc.errno == errno.ESRCH:
            return False
        if exc.errno == errno.EPERM:
            return True
        return None
    return True


def _is_pid_alive_windows(pid: int) -> bool | None:
    """Windows tanpa FFI: PID tidak bisa dibuktikan mati dari stdlib aman.

    Kembalikan None (tak pasti) sehingga kunci hanya diambil alih sesudah
    umur > stale_after * 4 (hard stale), sesuai spesifikasi tugas.
    Perilaku Windows nyata NOT VERIFIED sampai diuji di Windows.
    """
    return None


class CrossProcessFileLock:
    """Kunci file eksklusif lintas-proses berbasis O_CREAT|O_EXCL."""

    def __init__(
        self,
        lock_path: str | os.PathLike[str],
        timeout: float = 10.0,
        stale_after: float = 30.0,
    ) -> None:
        if timeout < 0:
            raise ValueError("timeout harus bernilai >= 0.")
        if stale_after <= 0:
            raise ValueError("stale_after harus bernilai > 0.")

        self.lock_path = Path(lock_path)
        self.timeout = float(timeout)
        self.stale_after = float(stale_after)
        self._token: str | None = None

    def _try_create_lock(self) -> str | None:
        token = secrets.token_hex(16)
        payload = json.dumps(
            {
                "pid": os.getpid(),
                "timestamp": time.time(),
                "token": token,
            },
            separators=(",", ":"),
        ).encode("utf-8")

        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
        try:
            fd = os.open(str(self.lock_path), flags, 0o600)
        except FileExistsError:
            return None

        try:
            view = memoryview(payload)
            written = 0
            while written < len(payload):
                written += os.write(fd, view[written:])
            try:
                os.fsync(fd)
            except OSError:
                pass
        except Exception:
            try:
                os.close(fd)
            finally:
                try:
                    os.unlink(self.lock_path)
                except OSError:
                    pass
            raise

        os.close(fd)
        return token

    def _read_lock_info(self) -> tuple[dict[str, object] | None, float | None]:
        try:
            st = os.stat(self.lock_path)
            with open(self.lock_path, "rb") as fh:
                raw = fh.read(_MAX_LOCK_READ_BYTES)
        except FileNotFoundError:
            return None, None
        except OSError:
            return None, None

        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None, st.st_mtime

        if not isinstance(parsed, dict):
            return None, st.st_mtime
        return parsed, st.st_mtime

    def _try_break_stale_lock(self) -> bool:
        info, mtime = self._read_lock_info()
        if mtime is None:
            return True

        now = time.time()
        ts = info.get("timestamp") if info is not None else None
        if isinstance(ts, (int, float)) and not isinstance(ts, bool):
            age = max(0.0, now - float(ts))
        else:
            age = max(0.0, now - mtime)

        hard_stale = age > (self.stale_after * _HARD_STALE_MULTIPLIER)
        dead_stale = False
        if not hard_stale and age >= self.stale_after and info is not None:
            pid = info.get("pid")
            if isinstance(pid, int) and not isinstance(pid, bool):
                dead_stale = is_pid_alive(pid) is False

        if not (hard_stale or dead_stale):
            return False

        old_token = info.get("token") if info is not None else None
        latest_info, _ = self._read_lock_info()
        if (
            isinstance(old_token, str)
            and latest_info is not None
            and latest_info.get("token") != old_token
        ):
            return False

        try:
            os.unlink(self.lock_path)
        except FileNotFoundError:
            return True
        except OSError:
            return False
        return True

    def acquire(self) -> CrossProcessFileLock:
        if self._token is not None:
            raise RuntimeError("Kunci sudah dipegang oleh instansi ini.")

        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.monotonic() + self.timeout
        delay = _INITIAL_POLL_DELAY
        stale_retries = 0

        while True:
            token = self._try_create_lock()
            if token is not None:
                self._token = token
                return self

            if stale_retries < 2 and self._try_break_stale_lock():
                stale_retries += 1
                continue

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise FileLockTimeout(
                    f"Gagal memperoleh kunci '{self.lock_path}' dalam {self.timeout:.2f} detik."
                )

            time.sleep(min(delay, remaining))
            delay = min(delay * _BACKOFF_FACTOR, _MAX_POLL_DELAY)

    def release(self) -> None:
        if self._token is None:
            return

        expected_token = self._token
        self._token = None

        info, _ = self._read_lock_info()
        if info is None:
            return

        current_token = info.get("token")
        if isinstance(current_token, str) and hmac.compare_digest(
            current_token.encode("utf-8"), expected_token.encode("utf-8")
        ):
            try:
                os.unlink(self.lock_path)
            except FileNotFoundError:
                pass

    def __enter__(self) -> CrossProcessFileLock:
        return self.acquire()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> Literal[False]:
        self.release()
        return False