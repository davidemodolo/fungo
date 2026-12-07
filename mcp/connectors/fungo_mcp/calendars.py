"""Calendar connector: CalDAV (read and write: iCloud, Fastmail, Nextcloud, Radicale...) or a
private iCal (ICS) address (read only: the only option for Google without OAuth).

The account is connected in the app (encrypted file, see common.py); ICS_URL in the environment
still works for older setups."""

from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import caldav
import httpx
import recurring_ical_events
from icalendar import Calendar, Event

from .common import NotConnected, credentials, make_server

mcp = make_server("calendar")
TZ = ZoneInfo(os.environ.get("TZ", "Europe/Rome"))


def _acct() -> dict:
    a = credentials("calendar")
    if not a and os.environ.get("ICS_URL"):
        a = {"kind": "ics", "ics_url": os.environ["ICS_URL"]}
    if not a:
        raise NotConnected("The calendar is not connected yet. Connect it in Menu, Apps.")
    return a


def attendees(event) -> list[str]:
    """Display names (or the mail address) of the invited people, at most 12."""
    raw = event.get("ATTENDEE") or []
    names = []
    for a in raw if isinstance(raw, list) else [raw]:
        name = str(a.params.get("CN", "")) if hasattr(a, "params") else ""
        names.append(name or str(a).removeprefix("mailto:").removeprefix("MAILTO:"))
    return names[:12]


def _iso(v) -> str:
    return v.isoformat() if hasattr(v, "isoformat") else str(v)


def _row(e) -> dict:
    return {"id": str(e.get("UID", "")), "title": str(e.get("SUMMARY", "")),
            "start": _iso(e["DTSTART"].dt), "end": _iso(e["DTEND"].dt) if e.get("DTEND") else "",
            "location": str(e.get("LOCATION", "")), "attendees": attendees(e)}


def _client(a: dict) -> caldav.DAVClient:
    return caldav.DAVClient(url=a["url"], username=a["user"], password=a["password"], timeout=30)


def _calendars(a: dict) -> list:
    cals = _client(a).principal().calendars()
    if a.get("calendar"):
        cals = [c for c in cals if (c.get_display_name() or "") == a["calendar"]] or cals
    return cals


@mcp.tool()
def list_events(days_ahead: int = 2) -> list[dict]:
    """List events from now until the given number of days ahead."""
    a = _acct()
    now = datetime.now(UTC)
    end = now + timedelta(days=max(1, min(days_ahead, 60)))
    out = []
    if a["kind"] == "ics":
        r = httpx.get(a["ics_url"], timeout=30, follow_redirects=True)
        r.raise_for_status()
        out = [_row(e) for e in recurring_ical_events.of(Calendar.from_ical(r.content)).between(now, end)]
    else:
        for cal in _calendars(a):
            for obj in cal.search(start=now, end=end, event=True, expand=True):
                out.append(_row(obj.icalendar_component))
    return sorted(out, key=lambda x: x["start"])[:200]


def _when(v: str) -> datetime:
    d = datetime.fromisoformat(v)
    return d if d.tzinfo else d.replace(tzinfo=TZ)


@mcp.tool()
def create_event(title: str, start: str, end: str = "", location: str = "") -> dict:
    """Create a calendar event. start and end are ISO dates like 2026-12-10T15:00."""
    a = _acct()
    if a["kind"] != "caldav":
        raise NotConnected("This calendar is connected read only (iCal address). Connect it with "
                           "CalDAV to create events.")
    s = _when(start)
    e = _when(end) if end else s + timedelta(hours=1)
    ev = Event()
    ev.add("uid", f"{uuid.uuid4()}@fungo")
    ev.add("dtstamp", datetime.now(UTC))
    ev.add("summary", title[:200])
    ev.add("dtstart", s)
    ev.add("dtend", e)
    if location:
        ev.add("location", location[:200])
    cal = Calendar()
    cal.add("prodid", "-//Fungo//EN")
    cal.add("version", "2.0")
    cal.add_component(ev)
    _calendars(a)[0].save_event(cal.to_ical().decode())
    return {"created": True, "title": title, "start": s.isoformat(), "end": e.isoformat()}


@mcp.tool()
def check_connection() -> dict:
    """Connect to the calendar and count the events of the next week, without reading them."""
    return {"ok": True, "events_next_7_days": len(list_events(7))}


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
