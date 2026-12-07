"""Client for the gatekeeper: MCP for tools, REST for confirmations and audit."""

from __future__ import annotations

import json
from typing import Any

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from .config import cfg


class Gatekeeper:
    def __init__(self, base: str | None = None):
        self.base = base or cfg.gatekeeper_url

    def _token(self, endpoint: str) -> str:
        return cfg.gk_interactive if endpoint == "interactive" else cfg.gk_background

    async def list_tools(self, endpoint: str) -> list[dict[str, Any]]:
        async with streamablehttp_client(f"{self.base}/mcp/{endpoint}",
                                         headers={"authorization": f"Bearer {self._token(endpoint)}"}
                                         ) as (r, w, _):
            async with ClientSession(r, w) as s:
                await s.initialize()
                res = await s.list_tools()
        return [{"name": t.name, "description": t.description or "", "schema": t.inputSchema}
                for t in res.tools]

    async def call(self, endpoint: str, name: str, args: dict[str, Any]) -> dict[str, Any]:
        async with streamablehttp_client(f"{self.base}/mcp/{endpoint}",
                                         headers={"authorization": f"Bearer {self._token(endpoint)}"},
                                         timeout=60) as (r, w, _):
            async with ClientSession(r, w) as s:
                await s.initialize()
                res = await s.call_tool(name, args)
        text = "".join(c.text for c in res.content if getattr(c, "type", "") == "text")
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"status": "error", "result": text}

    # admin REST ---------------------------------------------------------------
    async def admin(self, method: str, path: str, **kw) -> Any:
        async with httpx.AsyncClient(timeout=60) as c:
            r = await c.request(method, f"{self.base}/admin{path}",
                                headers={"authorization": f"Bearer {cfg.gk_admin}"}, **kw)
            r.raise_for_status()
            return r.json()
