# Klien MCP SSE ke Verity lokal.
import json
from .config import VERITY_SSE_URL


class VerityClient:
    # Pembungkus ClientSession MCP untuk tool Verity.
    def __init__(self, url=None):
        self.url = url or VERITY_SSE_URL
        self.session = None
        self._cm = None
        self._sm = None

    async def connect(self):
        from mcp.client.sse import sse_client
        from mcp import ClientSession
        self._cm = sse_client(self.url)
        read, write = await self._cm.__aenter__()
        self._sm = ClientSession(read, write)
        self.session = await self._sm.__aenter__()
        await self.session.initialize()
        return self

    async def close(self):
        if self._sm is not None:
            await self._sm.__aexit__(None, None, None)
        if self._cm is not None:
            await self._cm.__aexit__(None, None, None)

    async def list_tools(self):
        res = await self.session.list_tools()
        return [t.name for t in res.tools]

    async def call(self, name, args=None):
        res = await self.session.call_tool(name, args or {})
        texts = []
        for c in res.content:
            t = getattr(c, "text", None)
            if t is not None:
                texts.append(t)
        joined = chr(10).join(texts)
        try:
            return json.loads(joined)
        except Exception:
            return {"raw": joined[:2000]}
