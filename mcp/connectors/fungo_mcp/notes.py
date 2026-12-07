"""Notes connector: reads the whole notes folder, writes only inside the Fungo/ subfolder."""

from __future__ import annotations

import os
from pathlib import Path

from .common import make_server

ROOT = Path(os.environ.get("NOTES_DIR", "/notes")).resolve()
WRITE_DIR = "Fungo"

mcp = make_server("notes")


def _safe(rel: str, write: bool = False) -> Path:
    p = (ROOT / rel).resolve()
    if not p.is_relative_to(ROOT):
        raise ValueError("path outside the notes folder")
    if write and not p.is_relative_to(ROOT / WRITE_DIR):
        raise ValueError(f"notes can only be written inside {WRITE_DIR}/")
    return p


@mcp.tool()
def list_notes(folder: str = "") -> list[str]:
    """List note files (relative paths)."""
    base = _safe(folder)
    return sorted(str(p.relative_to(ROOT)) for p in base.rglob("*")
                  if p.is_file() and p.suffix in (".md", ".txt") and ".git" not in p.parts)[:500]


@mcp.tool()
def read_note(path: str) -> str:
    """Read a note."""
    return _safe(path).read_text(errors="replace")[:20000]


@mcp.tool()
def search_notes(query: str, limit: int = 20) -> list[dict]:
    """Case insensitive text search across notes."""
    q, out = query.lower(), []
    for p in ROOT.rglob("*"):
        if p.is_file() and p.suffix in (".md", ".txt") and ".git" not in p.parts:
            text = p.read_text(errors="replace")
            i = text.lower().find(q)
            if i >= 0:
                out.append({"path": str(p.relative_to(ROOT)), "snippet": text[max(0, i - 60):i + 120]})
        if len(out) >= limit:
            break
    return out


@mcp.tool()
def write_note(path: str, content: str) -> dict:
    """Create or overwrite a note. Only allowed inside the Fungo/ folder."""
    p = _safe(path if path.startswith(WRITE_DIR + "/") else f"{WRITE_DIR}/{path}", write=True)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)
    return {"written": str(p.relative_to(ROOT))}


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
