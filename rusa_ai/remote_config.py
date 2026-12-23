"""Konfigurasi klien MCP remote (arsitektur split RusaAi lokal + MCP di VPS).

Fail-closed: endpoint/token kosong, placeholder, atau URL tidak aman =
konfigurasi ditolak sebelum ada panggilan jaringan apa pun. Nilai rahasia
hanya dari environment mesin; modul ini tidak pernah mencatat token.
"""
import ipaddress
import os
from urllib.parse import urlparse

PLACEHOLDER = "PLACEHOLDER_GANTI_DI_ENVIRONMENT_MESIN"
MIN_TOKEN_LEN = 16
MIN_TIMEOUT_SEC = 0.1
MAX_TIMEOUT_SEC = 60.0
ENV_CONNECT_TIMEOUT = "RUSA_MCP_CONNECT_TIMEOUT_SEC"
ENV_TOOL_TIMEOUT = "RUSA_MCP_TOOL_TIMEOUT_SEC"


def clamp_timeout(timeout_sec, label="timeout_sec"):
    try:
        value = float(timeout_sec)
    except (TypeError, ValueError):
        raise ValueError(f"{label} harus angka") from None
    return min(MAX_TIMEOUT_SEC, max(MIN_TIMEOUT_SEC, value))


def _is_loopback(host):
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def validate_remote_url(url, *, required_path, label):
    """URL remote wajib HTTPS; HTTP hanya untuk loopback (uji lokal)."""
    if not isinstance(url, str) or not url.strip() or len(url) > 512:
        raise ValueError(f"{label} tidak valid")
    url = url.strip()
    p = urlparse(url)
    if p.username or p.password:
        raise ValueError(f"{label} tidak boleh memuat kredensial di URL")
    if not p.hostname or p.hostname.endswith(".invalid"):
        raise ValueError(f"{label} masih placeholder/belum diatur")
    if p.scheme == "http":
        if not _is_loopback(p.hostname):
            raise ValueError(
                f"{label} HTTP non-loopback ditolak; wajib HTTPS atau tunnel privat")
    elif p.scheme != "https":
        raise ValueError(f"{label} wajib https (http hanya loopback)")
    if p.path not in (required_path, required_path + "/"):
        raise ValueError(f"{label} path harus {required_path}")
    return url


def validate_token(token, label):
    if not isinstance(token, str) or not token.strip():
        raise ValueError(f"{label} belum diatur; mode remote fail-closed")
    token = token.strip()
    if token == PLACEHOLDER or len(token) < MIN_TOKEN_LEN:
        raise ValueError(
            f"{label} tidak valid: atur token asli minimal "
            f"{MIN_TOKEN_LEN} karakter di environment mesin")
    return token


def resolve_remote_config(environ, *, url_env, token_env, required_path):
    """Baca endpoint+token+timeout dari environment; gagal tertutup."""
    env = os.environ if environ is None else environ
    url = env.get(url_env)
    if not url or not str(url).strip():
        raise ValueError(f"{url_env} belum diatur; mode remote fail-closed")
    token = validate_token(env.get(token_env), token_env)
    return {
        "url": validate_remote_url(url, required_path=required_path, label=url_env),
        "token": token,
        "connect_timeout_sec": clamp_timeout(
            env.get(ENV_CONNECT_TIMEOUT, 10.0), ENV_CONNECT_TIMEOUT),
        "tool_timeout_sec": clamp_timeout(
            env.get(ENV_TOOL_TIMEOUT, 15.0), ENV_TOOL_TIMEOUT),
    }


def _iter_exceptions(exc):
    yield exc
    for sub in getattr(exc, "exceptions", ()) or ():
        yield from _iter_exceptions(sub)
    cause = getattr(exc, "__cause__", None) or getattr(exc, "__context__", None)
    if cause is not None and cause is not exc:
        yield from _iter_exceptions(cause)


def error_kind(exc):
    """Klasifikasi kegagalan remote tanpa membocorkan rahasia."""
    for item in _iter_exceptions(exc):
        if isinstance(item, (TimeoutError,)) or type(item).__name__ in (
                "TimeoutError", "CancelledError"):
            # CancelledError dari wait_for yang kedaluwarsa di SDK anyio.
            if "cancel" in str(item).lower() or isinstance(item, TimeoutError):
                return "timeout"
        status = getattr(getattr(item, "response", None), "status_code", None)
        if status in (401, 403):
            return "auth_rejected"
        text = str(item)
        if "401" in text or "403" in text or "unauthorized" in text.lower():
            return "auth_rejected"
    for item in _iter_exceptions(exc):
        name = type(item).__name__.lower()
        if "connect" in name or "connection" in name:
            return "connection_failed"
    return "error"


def failure_dict(stage, exc, *, token=None, timeout_sec=None,
                 http_status=None):
    """Hasil kegagalan terstruktur; token disensor dari pesan apa pun.

    http_status dari event hook klien HTTP: SDK anyio mengubah penolakan
    401 menjadi CancelledError tanpa status, jadi status terakhir yang
    teramati adalah bukti auth ditolak.
    """
    message = f"{type(exc).__name__}: {exc}"
    if http_status is not None:
        message += f" (http {http_status})"
    if token:
        message = message.replace(token, "[REDACTED]")
    kind = error_kind(exc)
    if http_status in (401, 403):
        kind = "auth_rejected"
    elif kind == "error" and isinstance(exc, BaseException) and \
            type(exc).__name__ == "CancelledError":
        kind = "connection_failed"
    return {
        "stage": stage,
        "kind": kind,
        "error": message[:300],
        "timeout_sec": timeout_sec if kind == "timeout" else None,
    }
