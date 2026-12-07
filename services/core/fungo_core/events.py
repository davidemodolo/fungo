"""Tells the open app screens that something changed, so they reload their data without a page
refresh. One server sent events stream per open app; the message is only a hint (what changed),
never data: the screen asks the API again with its own session."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

KEEPALIVE = 25  # seconds: keeps proxies and phones from closing an idle stream


class Bus:
    def __init__(self) -> None:
        self._subs: set[asyncio.Queue[str]] = set()

    def publish(self, topic: str) -> None:
        for q in self._subs:
            try:
                q.put_nowait(topic)
            except asyncio.QueueFull:  # a stuck client misses hints, it reloads when it comes back
                pass

    async def stream(self, keepalive: float = KEEPALIVE) -> AsyncIterator[str]:
        q: asyncio.Queue[str] = asyncio.Queue(maxsize=50)
        self._subs.add(q)
        try:
            yield "retry: 5000\n\n"
            while True:
                try:
                    yield f"data: {await asyncio.wait_for(q.get(), keepalive)}\n\n"
                except TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            self._subs.discard(q)


# Requests that change nothing the screens show, or that announce it themselves when they finish.
QUIET = ("/api/chat", "/api/transcribe", "/api/login", "/api/logout", "/api/cloud/check")
# A card marked as seen: redrawing for it would only take the "new" highlight away at once.
QUIET_END = ("/seen",)


class AnnounceChanges:
    """ASGI middleware: any successful change made through the API (an approval, a dismissed card,
    a new account...) is announced, so a second device or tab updates on its own. Plain ASGI
    rather than BaseHTTPMiddleware, which would wrap the long lived event streams too."""

    def __init__(self, app: Any, bus: Bus) -> None:
        self.app, self.bus = app, bus

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        path = scope.get("path", "")
        if (scope["type"] != "http" or scope["method"] not in ("POST", "PUT", "DELETE")
                or not path.startswith("/api/") or path.startswith(QUIET) or path.endswith(QUIET_END)):
            await self.app(scope, receive, send)
            return
        status = 0

        async def watch(message: dict) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        await self.app(scope, receive, watch)
        if 0 < status < 400:
            self.bus.publish(path.removeprefix("/api/").split("/")[0])
