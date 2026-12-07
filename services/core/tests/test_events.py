"""Screens update without a page reload: changes and finished jobs are announced on /api/events."""

from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from fungo_core.app import create_app
from fungo_core.events import Bus

from .test_api import SETUP


async def test_bus_delivers_to_every_open_stream_and_keeps_alive():
    bus = Bus()
    a, b = bus.stream(keepalive=0.05), bus.stream(keepalive=0.05)
    assert await anext(a) == await anext(b) == "retry: 5000\n\n"
    first = asyncio.ensure_future(anext(a))
    second = asyncio.ensure_future(anext(b))
    await asyncio.sleep(0)
    bus.publish("cards")
    assert await first == await second == "data: cards\n\n"
    assert await anext(a) == ": keepalive\n\n"
    await a.aclose()
    await b.aclose()
    assert not bus._subs


def test_changes_through_the_api_are_announced(env):
    seen: list[str] = []
    env.bus.publish = seen.append
    client = TestClient(create_app(env, run_background=False))
    client.post("/api/setup/complete", json=SETUP)
    client.get("/api/cards")
    client.post("/api/cards/1/seen")             # not worth a redraw
    client.post("/api/cards/1/dismiss")
    client.post("/api/cards/x/dismiss")           # refused (422): nothing changed
    client.put("/api/memory/nope", json={"text": "x"})  # refused (404)
    assert seen == ["setup", "cards"]


def test_events_need_a_session(env):
    assert TestClient(create_app(env, run_background=False)).get("/api/events").status_code == 401


async def test_finished_jobs_are_announced(env):
    seen: list[str] = []
    env.bus.publish = seen.append

    async def boom():
        raise RuntimeError("down")

    env.jobs.register("boom", boom)
    await env.jobs.run("boom")
    assert seen == ["job:boom"]
