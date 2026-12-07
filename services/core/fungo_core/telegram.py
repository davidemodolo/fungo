"""Optional Telegram bridge (long polling). Only the configured user id is served."""

from __future__ import annotations

import asyncio
import logging

import httpx

from .agent import Agent
from .config import cfg

log = logging.getLogger("fungo.telegram")


async def run(agent: Agent) -> None:
    if not (cfg.telegram_token and cfg.telegram_user):
        return
    api = f"https://api.telegram.org/bot{cfg.telegram_token}"
    offset = 0
    convs: dict[str, str] = {}
    async with httpx.AsyncClient(timeout=70) as c:
        while True:
            try:
                r = await c.get(f"{api}/getUpdates", params={"timeout": 50, "offset": offset})
                for u in r.json().get("result", []):
                    offset = u["update_id"] + 1
                    msg = u.get("message") or {}
                    sender = str((msg.get("from") or {}).get("id", ""))
                    text = msg.get("text")
                    if sender != cfg.telegram_user or not text:
                        continue  # anyone else is silently ignored
                    answer = ""
                    async for ev in agent.chat(text, convs.get(sender), channel="telegram"):
                        if ev["type"] == "start":
                            convs[sender] = ev["conversation_id"]
                        elif ev["type"] == "delta":
                            answer += ev["text"]
                        elif ev["type"] == "error":
                            answer = ev["message"]
                    await c.post(f"{api}/sendMessage",
                                 json={"chat_id": msg["chat"]["id"], "text": answer or "(no answer)"})
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                log.warning("telegram error: %s", e)
                await asyncio.sleep(10)
