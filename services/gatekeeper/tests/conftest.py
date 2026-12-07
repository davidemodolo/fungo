from __future__ import annotations

import pytest

from gatekeeper.engine import Engine
from gatekeeper.policy import ConnectorPolicy, Policy
from gatekeeper.store import Store
from gatekeeper.upstream import UpstreamTool


class FakeUpstream:
    def __init__(self):
        self.calls: list[tuple[str, str, dict]] = []

    async def list_tools(self, connector):
        schema = {"type": "object", "properties": {}}
        return [
            UpstreamTool("search_messages", "search", schema),
            UpstreamTool("send_message", "send", schema),
            UpstreamTool("brand_new_tool", "unlisted, must count as write", schema),
        ]

    async def call_tool(self, connector, tool, args):
        self.calls.append((connector, tool, args))
        return {"is_error": False, "text": "done"}


def make_engine(tmp_path, mode="review", limit=20):
    policy = Policy(
        connectors={"mail": ConnectorPolicy(
            name="mail", url="http://x", mode=mode,
            tools={"search_messages": "read", "send_message": "write"})},
        write_per_hour=limit,
    )
    up = FakeUpstream()
    events = []

    async def notifier(kind, payload):
        events.append((kind, payload))

    return Engine(policy, Store(str(tmp_path / "g.sqlite")), up, notifier), up, events


@pytest.fixture
def env(tmp_path):
    return make_engine(tmp_path)
