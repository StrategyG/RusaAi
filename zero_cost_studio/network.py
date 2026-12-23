"""Transport jaringan native Zero-Cost Studio MCP (streamable HTTP).

Mode ini untuk arsitektur split: RusaAi lokal, Studio MCP di VPS.
Mode stdio lama di ``server.py`` tidak berubah dan tetap default.

Keamanan fail-closed:
- Bind default loopback (127.0.0.1).
- Bind non-loopback WAJIB token autentikasi dari environment
  ``STUDIO_MCP_AUTH_TOKEN``; tanpa token server menolak start.
- Token yang diatur (termasuk di loopback) ditegakkan pada setiap
  permintaan HTTP: ``Authorization: Bearer <token>``.
- Token tidak pernah dicatat di log; access log uvicorn dimatikan.
- Transport ini HTTP polos: di VPS WAJIB ditaruh di belakang TLS
  (reverse proxy HTTPS) atau tunnel privat. Jangan ekspos port ini
  langsung ke internet.

SDK ``mcp`` (FastMCP) sudah dependency bundle; uvicorn/starlette
adalah dependency inti SDK tersebut, bukan dependency baru.
"""
import hmac
import ipaddress
import os

from .server import SERVER_INFO, call_tool

ENV_TOKEN = "STUDIO_MCP_AUTH_TOKEN"
ENV_HOST = "STUDIO_MCP_HOST"
ENV_PORT = "STUDIO_MCP_PORT"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8101
MIN_TOKEN_LEN = 16
_PLACEHOLDER = "PLACEHOLDER_GANTI_DI_ENVIRONMENT_MESIN"


def _is_loopback(host):
    if host in ("localhost",):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def resolve_config(host=None, port=None, token=None, environ=None):
    """Validasi konfigurasi jaringan; gagal tertutup bila tidak aman.

    Mengembalikan dict {host, port, token}. Token None berarti mode
    loopback tanpa autentikasi (hanya untuk pemakaian lokal).
    """
    env = os.environ if environ is None else environ
    host = host if host is not None else env.get(ENV_HOST, DEFAULT_HOST)
    if port is None:
        raw = env.get(ENV_PORT, str(DEFAULT_PORT))
        try:
            port = int(raw)
        except (TypeError, ValueError):
            raise ValueError(f"{ENV_PORT} harus angka port") from None
    if not isinstance(host, str) or not host.strip():
        raise ValueError("host tidak valid")
    host = host.strip()
    if isinstance(port, bool) or not isinstance(port, int) or not (0 <= port <= 65535):
        raise ValueError("port tidak valid")
    if token is None:
        token = env.get(ENV_TOKEN) or None
    if token is not None:
        if not isinstance(token, str) or token == _PLACEHOLDER or len(token) < MIN_TOKEN_LEN:
            raise ValueError(
                f"{ENV_TOKEN} tidak valid: atur token asli minimal "
                f"{MIN_TOKEN_LEN} karakter di environment mesin"
            )
    if not _is_loopback(host) and token is None:
        raise ValueError(
            f"bind non-loopback ({host}) ditolak tanpa {ENV_TOKEN}; "
            "atur token autentikasi di environment mesin"
        )
    return {"host": host, "port": port, "token": token}


class BearerAuthMiddleware:
    """ASGI middleware: tolak permintaan HTTP tanpa Bearer token benar."""

    def __init__(self, app, token):
        self.app = app
        self._token = token.encode("utf-8")

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        provided = None
        for name, value in scope.get("headers", []):
            if name.lower() == b"authorization":
                provided = value
                break
        ok = False
        if provided is not None:
            parts = provided.split(None, 1)
            if len(parts) == 2 and parts[0].lower() == b"bearer":
                ok = hmac.compare_digest(parts[1].strip(), self._token)
        if not ok:
            body = b'{"error":"unauthorized"}'
            await send({
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                    (b"www-authenticate", b"Bearer"),
                ],
            })
            await send({"type": "http.response.body", "body": body})
            return
        await self.app(scope, receive, send)


def make_network_app(host=None, port=None, token=None, environ=None):
    """Bangun aplikasi ASGI streamable HTTP; mengembalikan (app, config)."""
    config = resolve_config(host, port, token, environ)
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError:
        raise RuntimeError(
            "SDK mcp tidak tersedia; mode jaringan butuh dependency bundle "
            "'mcp' (mode stdio tetap stdlib saja)"
        ) from None

    mcp = FastMCP(SERVER_INFO["name"], host=config["host"], port=config["port"])

    @mcp.tool()
    def studio_health() -> dict:
        """Status server studio, selalu cost 0"""
        return call_tool("studio_health")

    @mcp.tool()
    def routing_decide(task: str = "", tool: str | None = None,
                       args: dict | None = None) -> dict:
        """Keputusan routing T0-T4 untuk task/tool"""
        return call_tool("routing_decide",
                         {"task": task, "tool": tool, "args": args or {}})

    @mcp.tool()
    def routing_eval120() -> dict:
        """Eval keamanan routing 120 kasus offline, cost 0"""
        return call_tool("routing_eval120")

    @mcp.tool()
    def policy_evaluate(tool: str = "", args: dict | None = None) -> dict:
        """Evaluasi PolicyEngine untuk tool+args"""
        return call_tool("policy_evaluate", {"tool": tool, "args": args or {}})

    @mcp.tool()
    def manifest_verify(directory: str = ".") -> dict:
        """Verifikasi MANIFEST.sha256 di direktori (root server yang diizinkan)"""
        return call_tool("manifest_verify", {"directory": directory})

    @mcp.tool()
    def cost_report() -> dict:
        """Laporan biaya: selalu 0, tanpa API eksternal"""
        return call_tool("cost_report")

    app = mcp.streamable_http_app()
    if config["token"] is not None:
        app = BearerAuthMiddleware(app, config["token"])
    return app, config


def serve_network(host=None, port=None, token=None, environ=None):
    """Jalankan server streamable HTTP (blocking)."""
    app, config = make_network_app(host, port, token, environ)
    import uvicorn

    uvicorn.run(app, host=config["host"], port=config["port"],
                access_log=False, log_level="warning")
