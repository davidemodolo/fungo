"""Collectors: scheduled readers that turn external data into events.

They talk only to the gatekeeper's /mcp/background endpoint, which exposes read tools only."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from .db import DB
from .gk import Gatekeeper


def items(res: dict[str, Any]) -> list[dict]:
    """Extract the list returned by a connector tool from a gatekeeper answer."""
    data = res.get("data")
    if isinstance(data, dict) and "result" in data:
        data = data["result"]
    if isinstance(data, list):
        return [d for d in data if isinstance(d, dict)]
    if isinstance(data, dict):
        return [data]
    text = str(res.get("result", ""))
    try:                                   # the whole text may be one (multi line) JSON value
        whole = json.loads(text)
        return [x for x in (whole if isinstance(whole, list) else [whole]) if isinstance(x, dict)]
    except json.JSONDecodeError:
        pass
    out = []
    for line in text.splitlines():
        try:
            v = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(v, dict):
            out.append(v)
        elif isinstance(v, list):
            out.extend(x for x in v if isinstance(x, dict))
    return out


def add_event(db: DB, source: str, kind: str, external_id: str, title: str, payload: dict,
              occurred_at: str = "", processed: bool = False) -> bool:
    try:
        n = db.x(
            "INSERT OR IGNORE INTO events(source,kind,external_id,occurred_at,ingested_at,title,"
            "payload_json,untrusted,processed_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (source, kind, external_id, occurred_at, time.time(), title[:200],
             json.dumps(payload, ensure_ascii=False), 1, time.time() if processed else None))
    except Exception:  # noqa: BLE001
        return False
    return bool(n)


class Collectors:
    def __init__(self, db: DB, gk: Gatekeeper):
        self.db, self.gk = db, gk

    async def mail(self) -> int:
        res = await self.gk.call("background", "mail__search_messages",
                                 {"unread_only": True, "limit": 20})
        new = 0
        for m in items(res):
            mid = str(m.get("id", ""))
            if not mid or self.db.one("SELECT 1 FROM events WHERE source='mail' AND external_id=?", (mid,)):
                continue
            full = items(await self.gk.call("background", "mail__get_message", {"id": mid}))
            full = full[0] if full else m
            payload = {k: str(full.get(k, ""))[:3000] for k in ("from", "to", "subject", "date", "body")}
            new += add_event(self.db, "mail", "email", mid, payload["subject"] or "(no subject)",
                             payload, payload["date"])
        return new

    async def calendar(self) -> int:
        res = await self.gk.call("background", "calendar__list_events", {"days_ahead": 2})
        new = 0
        for e in items(res):
            eid = f"{e.get('id', '')}@{e.get('start', '')}"
            new += add_event(self.db, "calendar", "calendar_event", eid, str(e.get("title", "")),
                             {**{k: str(e.get(k, "")) for k in ("title", "start", "end")},
                              "attendees": [str(a)[:60] for a in (e.get("attendees") or [])][:12]},
                             str(e.get("start", "")))
        return new

    async def notes(self) -> int:
        listing = await self.gk.call("background", "notes__list_notes", {})
        paths = [p for p in (listing.get("data", {}) or {}).get("result", []) if isinstance(p, str)]
        if not paths:
            try:
                paths = [p for p in json.loads(listing.get("result", "[]"))]
            except (json.JSONDecodeError, TypeError):
                paths = []
        first_run = not self.db.one("SELECT 1 FROM events WHERE source='notes' LIMIT 1")
        new = 0
        for path in [p for p in paths if not p.startswith("Fungo/")][:60]:
            r = await self.gk.call("background", "notes__read_note", {"path": path})
            text = str(r.get("result", ""))
            digest = hashlib.sha1(text.encode()).hexdigest()[:10]
            # The first run only records a baseline: existing notes are not "news".
            new += add_event(self.db, "notes", "note_changed", f"{path}#{digest}", path,
                             {"path": path, "text": text[:3000]}, processed=first_run)
        return new
