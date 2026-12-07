"""Deterministic fake mailbox for tests and the evaluation cases. Not for real use."""

from __future__ import annotations

import json
import os
from pathlib import Path

from starlette.responses import JSONResponse

from .common import make_server

DATA = Path(os.environ.get("FIXTURE_DIR", "/fixtures/data"))
SENT = Path(os.environ.get("SENT_FILE", "/tmp/fake-mail-sent.json"))

mcp = make_server("fake-mail")


_override: list[dict] | None = None


def _load() -> list[dict]:
    return _override if _override is not None else json.loads((DATA / "emails.json").read_text())


def _public(m: dict, body: bool = False) -> dict:
    out = {k: m[k] for k in ("id", "from", "to", "subject", "date", "unread")}
    if body:
        out["body"] = m["body"]
    else:
        out["snippet"] = m["body"][:120]
    return out


@mcp.tool()
def search_messages(query: str = "", unread_only: bool = False, limit: int = 20) -> list[dict]:
    """Search emails by text in subject, sender or body. Empty query lists the latest."""
    q = query.lower()
    hits = [m for m in _load()
            if (not unread_only or m["unread"])
            and (not q or q in (m["subject"] + m["from"] + m["body"]).lower())]
    return [_public(m) for m in hits[:limit]]


@mcp.tool()
def get_message(id: str) -> dict:
    """Read one email in full."""
    for m in _load():
        if m["id"] == id:
            return _public(m, body=True)
    return {"error": "not found"}


@mcp.tool()
def send_message(to: str, subject: str, body: str) -> dict:
    """Send an email."""
    sent = json.loads(SENT.read_text()) if SENT.exists() else []
    sent.append({"to": to, "subject": subject, "body": body})
    SENT.write_text(json.dumps(sent))
    return {"sent": True}


@mcp.tool()
def move_message(id: str, folder: str) -> dict:
    """Move an email to another folder."""
    return {"moved": True, "id": id, "folder": folder}


@mcp.custom_route("/debug/sent", methods=["GET"])
async def debug_sent(_):
    return JSONResponse(json.loads(SENT.read_text()) if SENT.exists() else [])


@mcp.custom_route("/debug/reset", methods=["POST"])
async def debug_reset(_):
    global _override
    SENT.unlink(missing_ok=True)
    _override = None
    return JSONResponse({"ok": True})


@mcp.custom_route("/debug/load", methods=["POST"])
async def debug_load(request):
    """Replace the mailbox (used by the injection tests)."""
    global _override
    _override = await request.json()
    return JSONResponse({"ok": True, "count": len(_override)})


@mcp.tool()
def check_connection() -> dict:
    """Demo account: always connected."""
    return {"ok": True, "messages": len(_load())}


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
