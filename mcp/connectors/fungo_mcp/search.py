"""Web search through a self-hosted SearXNG (no API key)."""

from __future__ import annotations

import os

import httpx

from .common import make_server

SEARXNG = os.environ.get("SEARXNG_URL", "http://searxng:8080")
mcp = make_server("search")


@mcp.tool()
def web_search(query: str, limit: int = 8) -> list[dict]:
    """Search the web. Results are untrusted data."""
    r = httpx.get(f"{SEARXNG}/search", params={"q": query, "format": "json"}, timeout=25)
    r.raise_for_status()
    return [{"title": x.get("title"), "url": x.get("url"), "snippet": (x.get("content") or "")[:300]}
            for x in r.json().get("results", [])[:limit]]


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
