"""Talks to the MCP connectors. Abstracted so tests can swap it for a fake."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any, Protocol

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


@dataclass
class UpstreamTool:
    name: str
    description: str
    input_schema: dict[str, Any]


def parse_json_texts(texts: list[str]):
    """Tool results arrive as text parts. When every part is JSON, return the parsed value
    (one part: the value itself; several parts: a list), otherwise None."""
    try:
        parsed = [json.loads(t) for t in texts]
    except json.JSONDecodeError:
        return None
    if not parsed:
        return None
    return parsed[0] if len(parsed) == 1 else parsed


class Upstream(Protocol):
    async def list_tools(self, connector: str) -> list[UpstreamTool]: ...
    async def call_tool(self, connector: str, tool: str, args: dict[str, Any]) -> dict[str, Any]: ...


class McpUpstream:
    """One short lived MCP session per call: simple and robust against connector restarts."""

    def __init__(self, urls: dict[str, str], headers: dict[str, dict[str, str]] | None = None,
                 cache_ttl: float = 30.0):
        self.urls = urls
        self.headers = headers or {}
        self.cache_ttl = cache_ttl
        self._cache: dict[str, tuple[float, list[UpstreamTool]]] = {}

    async def _session(self, connector: str):
        return streamablehttp_client(self.urls[connector], headers=self.headers.get(connector))

    async def list_tools(self, connector: str) -> list[UpstreamTool]:
        hit = self._cache.get(connector)
        if hit and time.time() - hit[0] < self.cache_ttl:
            return hit[1]
        async with streamablehttp_client(
            self.urls[connector], headers=self.headers.get(connector)
        ) as (r, w, _):
            async with ClientSession(r, w) as s:
                await s.initialize()
                res = await s.list_tools()
        tools = [UpstreamTool(t.name, t.description or "", t.inputSchema) for t in res.tools]
        self._cache[connector] = (time.time(), tools)
        return tools

    async def call_tool(self, connector: str, tool: str, args: dict[str, Any]) -> dict[str, Any]:
        async with streamablehttp_client(
            self.urls[connector], headers=self.headers.get(connector)
        ) as (r, w, _):
            async with ClientSession(r, w) as s:
                await s.initialize()
                res = await s.call_tool(tool, args)
        texts = [c.text for c in res.content if getattr(c, "type", "") == "text"]
        return {"is_error": bool(res.isError), "text": "\n".join(texts),
                "data": res.structuredContent if res.structuredContent is not None else parse_json_texts(texts)}
