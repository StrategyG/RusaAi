"""Klien probe MCP remote (VPS) untuk aplikasi web lokal RusaAi.

Arsitektur deployment (keputusan pemilik 23 Des 2026): RusaAi berjalan
lokal; Verity MCP dan Zero-Cost Studio MCP berjalan di VPS. Modul ini
hanya membaca endpoint/token dari environment variable mesin lokal,
memprobe endpoint MCP lewat HTTP(S) JSON-RPC (transport streamable
HTTP; respons JSON maupun SSE diterima), dan melaporkan status apa
adanya. Tanpa konfigurasi endpoint, statusnya NOT VERIFIED — tidak ada
URL bawaan/karangan.

Keamanan:
- https wajib untuk host non-loopback; http hanya loopback (uji lokal).
- URL berkredensial (user:pass@) dan skema lain ditolak.
- Redirect tidak diikuti (terutama ke host lain).
- Token hanya dikirim sebagai header Authorization Bearer; token dan
  query string URL tidak pernah masuk output/log.
- Timeout singkat terkonfigurasi, respons dibatasi ukurannya.
Stdlib saja, tanpa dependency baru.
"""
import json
import os
import socket
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

ENV_VERITY_URL = "RUSAAI_VERITY_MCP_URL"
ENV_VERITY_TOKEN = "RUSAAI_VERITY_MCP_TOKEN"
ENV_STUDIO_URL = "RUSAAI_STUDIO_MCP_URL"
ENV_STUDIO_TOKEN = "RUSAAI_STUDIO_MCP_TOKEN"
ENV_TIMEOUT = "RUSAAI_MCP_TIMEOUT_SEC"

PROTOCOL_VERSION = "2025-03-26"
MAX_RESPONSE = 262144  # 256 KB
_LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}


def _timeout():
    raw = os.environ.get(ENV_TIMEOUT, "").strip()
    try:
        value = float(raw) if raw else 5.0
    except ValueError:
        value = 5.0
    return max(1.0, min(30.0, value))


def validate_url(url):
    """Kembalikan (ok, pesan). Pesan tidak memuat query/kredensial URL."""
    if not isinstance(url, str) or not url.strip():
        return False, "URL kosong"
    url = url.strip()
    if any(c.isspace() for c in url):
        return False, "URL mengandung spasi"
    try:
        p = urlparse(url)
        port = p.port  # memicu ValueError bila port tidak valid
    except ValueError:
        return False, "URL/port tidak valid"
    if p.scheme not in ("https", "http"):
        return False, "skema URL ditolak (hanya https; http khusus loopback)"
    if p.username or p.password:
        return False, "URL berkredensial (user:pass@) ditolak; pakai token via env"
    if p.fragment:
        return False, "URL berfragment ditolak"
    host = (p.hostname or "").lower()
    if not host:
        return False, "URL tanpa host ditolak"
    if p.scheme == "http" and host not in _LOOPBACK_HOSTS:
        return False, "http non-loopback ditolak; endpoint VPS wajib https"
    _ = port
    return True, ""


def endpoint_display(url):
    """Skema+host+port+path saja; query string tidak pernah ditampilkan."""
    try:
        p = urlparse(url.strip())
        host = p.hostname or ""
        if ":" in host and not host.startswith("["):
            host = "[%s]" % host
        port = (":%d" % p.port) if p.port else ""
        return "%s://%s%s%s" % (p.scheme, host, port, p.path or "")
    except Exception:
        return "(endpoint tidak valid)"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # jangan ikuti redirect; HTTPError 3xx dilaporkan apa adanya


def _parse_rpc_body(raw, content_type):
    """Parse body JSON atau SSE (baris data:) menjadi objek JSON-RPC."""
    text = raw.decode("utf-8", errors="replace").strip()
    if not text:
        return None
    if "text/event-stream" in (content_type or "") or text.startswith(("event:", "data:")):
        found = None
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("data:"):
                payload = line[5:].strip()
                if not payload or payload == "[DONE]":
                    continue
                try:
                    obj = json.loads(payload)
                except ValueError:
                    continue
                if isinstance(obj, dict) and ("result" in obj or "error" in obj):
                    found = obj
        return found
    obj = json.loads(text)
    if isinstance(obj, list):  # batch: ambil respons pertama ber-result/error
        for item in obj:
            if isinstance(item, dict) and ("result" in item or "error" in item):
                return item
        return None
    return obj if isinstance(obj, dict) else None


class RemoteMcpError(Exception):
    pass


class RemoteMcpClient:
    """Satu sesi probe/call ke satu endpoint MCP remote."""

    def __init__(self, url, token=None, timeout=None):
        ok, msg = validate_url(url)
        if not ok:
            raise RemoteMcpError(msg)
        self.url = url.strip()
        self.token = token or None
        self.timeout = timeout if timeout is not None else _timeout()
        self.session_id = None
        self.protocol_version = None
        self.server_info = None
        self._next_id = 0
        self._opener = urllib.request.build_opener(_NoRedirect())

    def _post(self, payload):
        data = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": self.protocol_version or PROTOCOL_VERSION,
        }
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        req = urllib.request.Request(self.url, data=data, headers=headers,
                                     method="POST")
        try:
            with self._opener.open(req, timeout=self.timeout) as res:
                status = res.status
                ctype = res.headers.get("Content-Type", "")
                sid = res.headers.get("Mcp-Session-Id")
                raw = res.read(MAX_RESPONSE + 1)
        except urllib.error.HTTPError as e:
            try:
                e.read(MAX_RESPONSE + 1)
            except Exception:
                pass
            if e.code in (401, 403):
                raise RemoteMcpError(
                    "HTTP %d: autentikasi ditolak server MCP" % e.code)
            if 300 <= e.code < 400:
                raise RemoteMcpError(
                    "HTTP %d: redirect ditolak (tidak diikuti); "
                    "konfigurasikan URL final endpoint" % e.code)
            raise RemoteMcpError("HTTP %d dari endpoint MCP" % e.code)
        except (TimeoutError, socket.timeout):
            raise RemoteMcpError("timeout %.0f dtk menunggu endpoint MCP"
                                 % self.timeout)
        except urllib.error.URLError as e:
            reason = e.reason
            if isinstance(reason, (TimeoutError, socket.timeout)):
                raise RemoteMcpError("timeout %.0f dtk menunggu endpoint MCP"
                                     % self.timeout)
            raise RemoteMcpError("gagal terhubung ke endpoint MCP (%s)"
                                 % type(reason).__name__)
        except OSError as e:
            raise RemoteMcpError("gagal terhubung ke endpoint MCP (%s)"
                                 % type(e).__name__)
        if len(raw) > MAX_RESPONSE:
            raise RemoteMcpError("respons MCP melebihi batas %d byte"
                                 % MAX_RESPONSE)
        if sid:
            self.session_id = sid
        if status in (202, 204) or not raw.strip():
            return None
        try:
            return _parse_rpc_body(raw, ctype)
        except ValueError:
            raise RemoteMcpError("respons endpoint bukan JSON/SSE JSON-RPC")

    def _rpc(self, method, params=None):
        self._next_id += 1
        payload = {"jsonrpc": "2.0", "id": self._next_id, "method": method}
        if params is not None:
            payload["params"] = params
        obj = self._post(payload)
        if obj is None:
            raise RemoteMcpError("endpoint tidak mengembalikan hasil %s" % method)
        if "error" in obj and obj["error"]:
            err = obj["error"] if isinstance(obj["error"], dict) else {}
            raise RemoteMcpError("JSON-RPC error pada %s (kode %s)"
                                 % (method, err.get("code", "?")))
        result = obj.get("result")
        if not isinstance(result, dict):
            raise RemoteMcpError("hasil %s tidak berbentuk objek" % method)
        return result

    def initialize(self):
        result = self._rpc("initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "rusaai-webapp", "version": "1.2.0"},
        })
        pv = result.get("protocolVersion")
        self.protocol_version = pv if isinstance(pv, str) else PROTOCOL_VERSION
        info = result.get("serverInfo")
        if isinstance(info, dict):
            self.server_info = {
                "name": str(info.get("name", ""))[:128] or None,
                "version": str(info.get("version", ""))[:64] or None,
            }
        try:  # notifikasi initialized: best-effort, kegagalan tidak fatal
            self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        except RemoteMcpError:
            pass
        return result

    def list_tools(self):
        result = self._rpc("tools/list", {})
        tools = result.get("tools")
        names = []
        if isinstance(tools, list):
            for t in tools[:200]:
                if isinstance(t, dict) and isinstance(t.get("name"), str):
                    names.append(t["name"][:128])
        return names

    def call_tool(self, name, arguments):
        result = self._rpc("tools/call",
                           {"name": name, "arguments": arguments or {}})
        if result.get("isError"):
            raise RemoteMcpError("tool remote %s mengembalikan error" % name)
        structured = result.get("structuredContent")
        if isinstance(structured, dict):
            return structured
        content = result.get("content")
        if isinstance(content, list):
            for item in content:
                if isinstance(item, dict) and isinstance(item.get("text"), str):
                    try:
                        parsed = json.loads(item["text"])
                    except ValueError:
                        continue
                    if isinstance(parsed, dict):
                        return parsed
        return {"result": "tool remote selesai tanpa structuredContent"}


def _config(env_url, env_token):
    url = os.environ.get(env_url, "").strip()
    token = os.environ.get(env_token, "").strip()
    return url, token


def probe_remote(label, env_url, env_token):
    """Status satu MCP remote; jujur NOT VERIFIED bila belum terkonfigurasi."""
    url, token = _config(env_url, env_token)
    base = {
        "label": label,
        "location": "remote (VPS)",
        "source": "remote VPS",
        "env_url": env_url,
        "env_token": env_token,
        "configured": bool(url),
        "auth_configured": bool(token),
        "endpoint": endpoint_display(url) if url else None,
        "ok": False,
        "tools": [],
        "tool_count": 0,
    }
    if not url:
        base.update(status="NOT VERIFIED",
                    detail="belum terkonfigurasi: set %s (endpoint VPS belum "
                           "ditetapkan)" % env_url)
        return base
    ok, msg = validate_url(url)
    if not ok:
        base.update(status="URL DITOLAK", detail=msg)
        return base
    started = time.time()
    try:
        client = RemoteMcpClient(url, token)
        client.initialize()
        tools = client.list_tools()
    except RemoteMcpError as e:
        base.update(status="GAGAL", detail=str(e),
                    latency_ms=int((time.time() - started) * 1000))
        return base
    base.update(
        status="TERHUBUNG", ok=True, tools=tools, tool_count=len(tools),
        server=client.server_info, protocol_version=client.protocol_version,
        latency_ms=int((time.time() - started) * 1000),
        detail="initialize + tools/list berhasil dari endpoint terkonfigurasi")
    return base


def call_remote_studio_policy(tool, args):
    """tools/call policy_evaluate ke Zero-Cost Studio MCP remote (VPS)."""
    url, token = _config(ENV_STUDIO_URL, ENV_STUDIO_TOKEN)
    if not url:
        return {"ok": False, "status": "NOT VERIFIED", "source": "remote VPS",
                "detail": "belum terkonfigurasi: set %s" % ENV_STUDIO_URL}
    ok, msg = validate_url(url)
    if not ok:
        return {"ok": False, "status": "URL DITOLAK", "source": "remote VPS",
                "detail": msg}
    try:
        client = RemoteMcpClient(url, token)
        client.initialize()
        result = client.call_tool("policy_evaluate",
                                  {"tool": tool, "args": args or {}})
    except RemoteMcpError as e:
        return {"ok": False, "status": "GAGAL", "source": "remote VPS",
                "detail": str(e)}
    out = {"ok": True, "status": "TERHUBUNG", "source": "remote VPS"}
    out.update(result)
    return out
