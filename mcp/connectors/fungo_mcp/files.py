"""Read-only files connector. The volume is mounted :ro as well."""

from __future__ import annotations

import os
from pathlib import Path

from .common import make_server

ROOT = Path(os.environ.get("FILES_DIR", "/files")).resolve()
mcp = make_server("files")


def _safe(rel: str) -> Path:
    p = (ROOT / rel).resolve()
    if not p.is_relative_to(ROOT):
        raise ValueError("path outside the shared folder")
    return p


@mcp.tool()
def list_files(folder: str = "") -> list[str]:
    """List files (relative paths)."""
    return sorted(str(p.relative_to(ROOT)) for p in _safe(folder).rglob("*") if p.is_file())[:500]


@mcp.tool()
def read_file(path: str) -> str:
    """Read a text file (first 20000 characters)."""
    return _safe(path).read_text(errors="replace")[:20000]


@mcp.tool()
def search_files(query: str, limit: int = 20) -> list[dict]:
    """Search file names and text contents."""
    q, out = query.lower(), []
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        hit = q in p.name.lower()
        snippet = ""
        if not hit and p.stat().st_size < 1_000_000:
            try:
                t = p.read_text(errors="strict")
            except (UnicodeDecodeError, OSError):
                continue
            i = t.lower().find(q)
            if i >= 0:
                hit, snippet = True, t[max(0, i - 60):i + 120]
        if hit:
            out.append({"path": str(p.relative_to(ROOT)), "snippet": snippet})
        if len(out) >= limit:
            break
    return out


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
