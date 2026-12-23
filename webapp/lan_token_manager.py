# Modul hasil tugas coding Gemini Neon (23 Des 2026), diperiksa + dites Muse
# sebelum integrasi. Lihat docs/ANALISIS-GEMINI-NEON-RUSAAI-2026-12-24.md.
from __future__ import annotations

import hmac
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

TOKEN_NUM_BYTES = 32


@dataclass(frozen=True)
class _TokenRecord:
    token_bytes: bytes
    expires_at: float


class LanTokenManager:
    """Pengelola token akses LAN in-memory dengan TTL, grace rotasi, dan maks 2 token sah."""

    def __init__(
        self,
        ttl_seconds: float = 14400,
        grace_seconds: float = 300,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds harus bernilai > 0.")
        if grace_seconds < 0:
            raise ValueError("grace_seconds harus bernilai >= 0.")
        if not callable(clock):
            raise TypeError("clock harus dapat dipanggil (callable).")

        self.ttl_seconds = float(ttl_seconds)
        self.grace_seconds = float(grace_seconds)
        self._clock = clock
        self._primary: _TokenRecord | None = None
        self._grace: _TokenRecord | None = None
        self._lock = threading.RLock()

    def _prune_locked(self, now: float) -> None:
        if self._primary is not None and now >= self._primary.expires_at:
            self._primary = None
        if self._grace is not None and now >= self._grace.expires_at:
            self._grace = None

    def issue(self) -> str:
        """Menerbitkan token utama baru dan menggantikan token sebelumnya tanpa grace."""
        with self._lock:
            now = float(self._clock())
            token = secrets.token_urlsafe(TOKEN_NUM_BYTES)
            self._primary = _TokenRecord(
                token_bytes=token.encode("utf-8"),
                expires_at=now + self.ttl_seconds,
            )
            self._grace = None
            return token

    def adopt(self, token: str) -> str:
        """Adopsi token operator (env) sebagai token utama ber-TTL sama."""
        if not isinstance(token, str) or len(token) < 16:
            raise ValueError("token adopsi wajib teks >= 16 karakter")
        with self._lock:
            now = float(self._clock())
            self._primary = _TokenRecord(token.encode("utf-8"),
                                         now + self.ttl_seconds)
            self._grace = None
            return token

    def rotate(self) -> str:
        """Menerbitkan token baru sambil mempertahankan token utama lama selama grace_seconds."""
        with self._lock:
            now = float(self._clock())
            self._prune_locked(now)

            previous = self._primary
            token = secrets.token_urlsafe(TOKEN_NUM_BYTES)
            self._primary = _TokenRecord(
                token_bytes=token.encode("utf-8"),
                expires_at=now + self.ttl_seconds,
            )

            if previous is not None and self.grace_seconds > 0:
                grace_expiry = min(previous.expires_at, now + self.grace_seconds)
                if grace_expiry > now:
                    self._grace = _TokenRecord(
                        token_bytes=previous.token_bytes,
                        expires_at=grace_expiry,
                    )
                else:
                    self._grace = None
            else:
                self._grace = None

            return token

    def verify(self, token: object) -> bool:
        """Memverifikasi token secara constant-time; mengembalikan False tanpa raise untuk input tak sah."""
        if not isinstance(token, str) or not token:
            return False

        candidate = token.encode("utf-8")
        with self._lock:
            now = float(self._clock())
            self._prune_locked(now)

            matched = False
            if self._primary is not None:
                matched |= hmac.compare_digest(candidate, self._primary.token_bytes)
            if self._grace is not None:
                matched |= hmac.compare_digest(candidate, self._grace.token_bytes)
            return matched

    def revoke_all(self) -> None:
        """Mencabut seluruh token aktif (utama dan grace) seketika."""
        with self._lock:
            self._primary = None
            self._grace = None

    def seconds_until_expiry(self, token: object = None) -> float:
        """Mengembalikan sisa detik berlaku token utama (atau token tertentu bila diberikan)."""
        with self._lock:
            now = float(self._clock())
            self._prune_locked(now)

            if token is None:
                if self._primary is None:
                    return 0.0
                return max(0.0, self._primary.expires_at - now)

            if not isinstance(token, str) or not token:
                return 0.0

            candidate = token.encode("utf-8")
            remaining = 0.0
            if self._primary is not None and hmac.compare_digest(
                candidate, self._primary.token_bytes
            ):
                remaining = max(0.0, self._primary.expires_at - now)
            if self._grace is not None and hmac.compare_digest(
                candidate, self._grace.token_bytes
            ):
                remaining = max(remaining, max(0.0, self._grace.expires_at - now))
            return remaining