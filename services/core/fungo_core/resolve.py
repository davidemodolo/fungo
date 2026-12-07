"""Close the cards an action has taken care of.

A card like "Mario is waiting for a reply" is done once the reply is sent, whether it was approved
in the chat, on Home, from a notification, or sent freely. Only sent mail resolves cards for now.
"""

from __future__ import annotations

import json
import re
from email.utils import getaddresses, parseaddr

from .db import DB

_PREFIX = re.compile(r"^\s*((re|r|aw|sv|fw|fwd|i)\s*:\s*)+", re.IGNORECASE)


def _subject(s: str) -> str:
    return _PREFIX.sub("", s or "").strip().lower()


def after_action(db: DB, connector: str, tool: str, args: dict) -> list[int]:
    """Mark as done the cards resolved by an action that ran. Returns their ids."""
    if (connector, tool) == ("mail", "send_message"):
        return reply_sent(db, str(args.get("to", "")), str(args.get("subject", "")))
    return []


def reply_sent(db: DB, to: str, subject: str) -> list[int]:
    addrs = {a.lower() for _, a in getaddresses([to]) if a}
    if not addrs:
        return []
    from_them = {}
    for e in db.q("SELECT id, payload_json FROM events WHERE source='mail' AND kind='email'"):
        p = json.loads(e["payload_json"] or "{}")
        if parseaddr(p.get("from", ""))[1].lower() in addrs:
            from_them[e["id"]] = _subject(p.get("subject", ""))
    if not from_them:
        return []
    cards = [c for c in db.q("SELECT id, source_event_ids_json FROM cards "
                             "WHERE status NOT IN ('dismissed', 'done')")
             if set(json.loads(c["source_event_ids_json"] or "[]")) & from_them.keys()]
    # The reply's subject says which mail it answers; with one card for that sender, it is that one.
    same = {i for i, s in from_them.items() if s and s == _subject(subject)}
    hit = [c["id"] for c in cards if set(json.loads(c["source_event_ids_json"] or "[]")) & same]
    if not hit and len(cards) == 1:
        hit = [cards[0]["id"]]
    for cid in hit:
        db.x("UPDATE cards SET status='done' WHERE id=?", (cid,))
    return hit
