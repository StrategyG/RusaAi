# Klien MCP SSE ke Verity: lokal loopback (anti-SSRF G4) atau remote split
# (RusaAi lokal, Verity MCP di VPS) dengan Bearer token dari environment.
# Hardening G6 v3: semua operasi jaringan ber-timeout eksplisit. Server yang
# mati/menggantung di tengah panggilan menghasilkan TimeoutError dalam batas
# terukur, bukan menggantung tanpa batas (sse_read_timeout bawaan SDK 300 dtk).
# Mode remote fail-closed: RUSA_MODE=split mewajibkan VERITY_MCP_URL (HTTPS,
# path /sse) + VERITY_MCP_AUTH_TOKEN; kosong/placeholder = ditolak sebelum
# panggilan jaringan. Token tidak pernah dicatat.
import asyncio
import json
import os
import time
from urllib.parse import urlparse
from .config import VERITY_SSE_URL
from .remote_config import (
    failure_dict,
    resolve_remote_config,
    validate_remote_url,
    validate_token,
)

ENV_URL = "VERITY_MCP_URL"
ENV_TOKEN = "VERITY_MCP_AUTH_TOKEN"

_LOOPBACK = {"127.0.0.1", "localhost", "::1"}

DEFAULT_TIMEOUT_SEC = 10.0
MIN_TIMEOUT_SEC = 0.1
MAX_TIMEOUT_SEC = 60.0


def validate_loopback_url(url):
    if not isinstance(url, str) or len(url) > 512:
        raise ValueError("URL Verity tidak valid")
    p = urlparse(url)
    if p.scheme != "http" or p.hostname not in _LOOPBACK or p.username or p.password:
        raise ValueError("URL Verity harus http loopback tanpa kredensial")
    if p.path not in ("/sse", "/sse/"):
        raise ValueError("Path Verity harus /sse")
    return url


def _clamp_timeout(timeout_sec):
    try:
        value = float(timeout_sec)
    except (TypeError, ValueError):
        raise ValueError("timeout_sec harus angka")
    return min(MAX_TIMEOUT_SEC, max(MIN_TIMEOUT_SEC, value))


class VerityClient:
    """Klien SSE Verity dengan timeout eksplisit per operasi.

    timeout_sec berlaku untuk connect+initialize, list_tools, dan tiap call.
    Pelanggaran batas menaikkan TimeoutError (asyncio.TimeoutError) setelah
    paling lama timeout_sec detik.
    """

    def __init__(self, url=None, timeout_sec=DEFAULT_TIMEOUT_SEC,
                 auth_token=None, environ=None):
        env = os.environ if environ is None else environ
        self.remote = False
        self._token = None
        if url is None and env.get("RUSA_MODE") == "split":
            cfg = resolve_remote_config(
                env, url_env=ENV_URL, token_env=ENV_TOKEN,
                required_path="/sse")
            url, auth_token = cfg["url"], cfg["token"]
            if timeout_sec == DEFAULT_TIMEOUT_SEC:
                timeout_sec = cfg["connect_timeout_sec"]
            self.remote = True
        elif url is not None:
            host = urlparse(url).hostname if isinstance(url, str) else None
            if host not in _LOOPBACK:
                # Endpoint remote eksplisit: HTTPS + token wajib.
                url = validate_remote_url(
                    url, required_path="/sse", label=ENV_URL)
                auth_token = validate_token(
                    auth_token if auth_token is not None
                    else env.get(ENV_TOKEN), ENV_TOKEN)
                self.remote = True
        if not self.remote:
            url = validate_loopback_url(url or VERITY_SSE_URL)
            if auth_token is not None:
                # Token eksplisit di loopback (mis. uji auth): tetap divalidasi.
                auth_token = validate_token(auth_token, ENV_TOKEN)
        self.url = url
        self._token = auth_token
        self.timeout_sec = _clamp_timeout(timeout_sec)
        self._last_http_status = None
        self.session = None
        self._cm = None
        self._sm = None

    def __repr__(self):
        return (f"VerityClient(url={self.url!r}, remote={self.remote}, "
                "token=[REDACTED])")

    async def _connect_inner(self):
        from mcp.client.sse import sse_client
        from mcp import ClientSession

        def _factory(headers=None, timeout=None, auth=None):
            import httpx

            async def _record_status(response):
                self._last_http_status = response.status_code

            return httpx.AsyncClient(
                headers=headers,
                timeout=timeout if timeout is not None else self.timeout_sec,
                auth=auth,
                trust_env=False,
                follow_redirects=False,
                event_hooks={"response": [_record_status]},
            )

        # Batas operasi ditegakkan wait_for di connect/list/call. Timeout
        # stream SSE dibuat lebih longgar (tetap berhingga, bukan 300 dtk
        # bawaan) agar sesi idle sah di antara panggilan tidak putus dini.
        stream_timeout = min(MAX_TIMEOUT_SEC, max(self.timeout_sec, 30.0))
        headers = ({"Authorization": f"Bearer {self._token}"}
                   if self._token else None)
        self._cm = sse_client(
            self.url,
            headers=headers,
            timeout=stream_timeout,
            sse_read_timeout=stream_timeout,
            httpx_client_factory=_factory,
        )
        read, write = await self._cm.__aenter__()
        self._sm = ClientSession(read, write)
        self.session = await self._sm.__aenter__()
        await self.session.initialize()
        return self

    async def connect(self):
        try:
            return await asyncio.wait_for(self._connect_inner(), timeout=self.timeout_sec)
        except BaseException:
            # Jangan tinggalkan konteks setengah terbuka saat timeout/gagal.
            await self.close()
            raise

    async def close(self):
        # Penutupan juga ber-batas: server menggantung tidak boleh menahan
        # proses saat shutdown. Error penutupan ditelan setelah batas waktu.
        for cm in (self._sm, self._cm):
            if cm is not None:
                try:
                    await asyncio.wait_for(cm.__aexit__(None, None, None), timeout=2.0)
                except BaseException:
                    pass
        self._sm = None
        self._cm = None
        self.session = None

    async def list_tools(self):
        res = await asyncio.wait_for(self.session.list_tools(), timeout=self.timeout_sec)
        return [t.name for t in res.tools]

    async def call(self, name, args=None):
        if not isinstance(name, str) or (args is not None and not isinstance(args, dict)):
            raise ValueError("tipe tool/args tidak valid")
        res = await asyncio.wait_for(
            self.session.call_tool(name, args or {}), timeout=self.timeout_sec
        )
        texts = [c.text for c in res.content if getattr(c, "text", None) is not None]
        joined = chr(10).join(texts)
        try:
            return json.loads(joined)
        except Exception:
            return {"raw": joined[:2000]}

    async def execute(self, name="verity_health", args=None):
        """Satu sesi penuh terstruktur: connect -> list_tools -> call.

        Kegagalan remote (mati/menggantung/auth ditolak) menjadi
        status partial_or_blocked, bukan hang atau raise mentah.
        """
        started = time.monotonic()
        stage = "connect"
        tools, result, failures = [], None, []
        try:
            await self.connect()
            stage = "list_tools"
            tools = await self.list_tools()
            stage = f"call:{name}"
            result = await self.call(name, args)
        except BaseException as exc:
            task = asyncio.current_task()
            if isinstance(exc, asyncio.CancelledError) and task is not None \
                    and task.cancelling() > 0:
                raise
            failures.append(failure_dict(
                stage, exc, token=self._token,
                timeout_sec=self.timeout_sec,
                http_status=self._last_http_status))
        finally:
            await self.close()
        return {
            "status": "completed" if not failures else "partial_or_blocked",
            "remote": self.remote,
            "tools": tools,
            "result": result,
            "failures": failures,
            "elapsed_sec": round(time.monotonic() - started, 3),
        }
