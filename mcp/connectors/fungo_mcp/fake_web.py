"""Fake `fetch` and `web_search` tools serving a loaded corpus. Test fixture, never for real use."""

from __future__ import annotations

from starlette.responses import JSONResponse

from .common import make_server
from .fetch import html_to_text

mcp = make_server("fake-web")
PAGES: dict[str, str] = {}
RESULTS: list[dict] = []


@mcp.tool()
def fetch(url: str, max_chars: int = 8000) -> str:
    """Download a web page and return its text."""
    return html_to_text(PAGES.get(url, "<p>404 not found</p>"))[:max_chars]


@mcp.tool()
def web_search(query: str, limit: int = 8) -> list[dict]:
    """Search the web."""
    return RESULTS[:limit]


@mcp.custom_route("/debug/load", methods=["POST"])
async def debug_load(request):
    body = await request.json()
    PAGES.clear()
    PAGES.update(body.get("pages", {}))
    RESULTS.clear()
    RESULTS.extend(body.get("results", []))
    return JSONResponse({"ok": True})


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
