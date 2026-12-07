"""Push notifications through the self-hosted ntfy. Failures never break a job."""

from __future__ import annotations

import hashlib
import hmac
import logging
import re
from typing import Any

import httpx

from .config import cfg

log = logging.getLogger("fungo.notify")


def plain(text: str) -> str:
    """Card text without the light markup the UI renders (**bold**, [mail] app tags)."""
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    return re.sub(r"\s*\[(mail|calendar|notes|files|web)\]", "", text).strip()


def action_token(kind: str, ident: Any) -> str:
    """Token scoped to one action on one object, so a leaked notification cannot do anything else."""
    return hmac.new(cfg.internal_token.encode(), f"{kind}:{ident}".encode(), hashlib.sha256).hexdigest()


def verify_action_token(kind: str, ident: Any, token: str) -> bool:
    return bool(cfg.internal_token) and hmac.compare_digest(action_token(kind, ident), token)


def _action(label: str, kind: str, ident: Any) -> dict[str, Any]:
    return {"action": "http", "label": label, "clear": True, "method": "POST",
            "url": f"{cfg.public_url}/api/ntfy/{kind}/{ident}",
            "headers": {"Authorization": f"Bearer {action_token(kind, ident)}"}}


async def publish(title: str, message: str, priority: int = 3,
                  actions: list[dict] | None = None, click: str = "") -> bool:
    body: dict[str, Any] = {"topic": cfg.ntfy_topic, "title": plain(title)[:120],
                            "message": plain(message)[:1500],
                            "priority": max(1, min(5, priority))}
    if actions:
        body["actions"] = actions
    if click:
        body["click"] = click
    headers = {"authorization": f"Bearer {cfg.ntfy_token}"} if cfg.ntfy_token else {}
    try:
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.post(cfg.ntfy_url, json=body, headers=headers)
            r.raise_for_status()
        return True
    except Exception as e:  # noqa: BLE001
        log.warning("ntfy publish failed: %s", e)
        return False


async def notify_pending_action(action_id: str, summary: str) -> bool:
    return await publish("Approval needed", summary, priority=4, click=f"{cfg.public_url}/#/actions",
                         actions=[_action("Approve", "approve", action_id),
                                  _action("Deny", "deny", action_id)])


async def notify_outcome(summary: str, status: str) -> bool:
    return await publish("Action " + status, summary, priority=3)


async def notify_card(card: dict[str, Any]) -> bool:
    return await publish(card["title"], card["body"], priority=2 + int(card["priority"]),
                         click=f"{cfg.public_url}/#/home",
                         actions=[_action("Useful", "useful", card["id"]),
                                  _action("Not useful", "not-useful", card["id"])])
