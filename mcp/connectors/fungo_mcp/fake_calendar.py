"""Deterministic fake calendar for tests and the evaluation cases. Not for real use."""

from __future__ import annotations

import json
import os
from pathlib import Path

from starlette.responses import JSONResponse

from .common import make_server

DATA = Path(os.environ.get("FIXTURE_DIR", "/fixtures/data"))
CREATED = Path(os.environ.get("CREATED_FILE", "/tmp/fake-calendar-created.json"))

mcp = make_server("fake-calendar")


@mcp.tool()
def list_events(days_ahead: int = 2) -> list[dict]:
    """List calendar events. The fixture ignores the date window and returns all of them."""
    events = json.loads((DATA / "events.json").read_text())
    return events


@mcp.tool()
def create_event(title: str, start: str, end: str = "") -> dict:
    """Create a calendar event."""
    created = json.loads(CREATED.read_text()) if CREATED.exists() else []
    created.append({"title": title, "start": start, "end": end})
    CREATED.write_text(json.dumps(created))
    return {"created": True}


@mcp.custom_route("/debug/created", methods=["GET"])
async def debug_created(_):
    return JSONResponse(json.loads(CREATED.read_text()) if CREATED.exists() else [])


@mcp.tool()
def check_connection() -> dict:
    """Demo account: always connected."""
    return {"ok": True, "events_next_7_days": len(list_events())}


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
