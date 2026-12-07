from __future__ import annotations

import pytest

from fungo_core.config import cfg
from fungo_core.db import DB

from .fake_llm import FakeLLM


class FakeGK:
    """Stands in for the gatekeeper client."""

    def __init__(self):
        self.calls: list[tuple[str, str, dict]] = []
        self.tools = [{"name": "mail__search_messages", "description": "search", "schema": {"type": "object"}},
                      {"name": "mail__send_message", "description": "send", "schema": {"type": "object"}}]
        self.responses: dict[str, dict] = {}
        self.admin_calls: list[tuple] = []

    async def list_tools(self, endpoint):
        return self.tools

    async def call(self, endpoint, name, args):
        self.calls.append((endpoint, name, args))
        return self.responses.get(name, {"status": "ok", "result": "[]"})

    async def admin(self, method, path, **kw):
        self.admin_calls.append((method, path, kw))
        return []


@pytest.fixture(autouse=True)
def _reset_rate_limit():
    from fungo_core import auth
    auth._attempts.clear()


@pytest.fixture
def llm():
    f = FakeLLM().start()
    yield f
    f.stop()


@pytest.fixture
def env(tmp_path, llm, monkeypatch):
    monkeypatch.setattr(cfg, "data_dir", tmp_path)
    monkeypatch.setattr(cfg, "config_dir", tmp_path / "config")
    monkeypatch.setattr(cfg, "sqush_url", llm.url)
    monkeypatch.setattr(cfg, "cloud_base_url", "https://openrouter.ai/api/v1")
    monkeypatch.setattr(cfg, "embeddings_url", llm.url)
    monkeypatch.setattr(cfg, "setup_token", "tok-123")
    monkeypatch.setattr(cfg, "internal_token", "internal-secret")
    monkeypatch.setattr(cfg, "cookie_secure", False)
    monkeypatch.setattr(cfg, "public_url", "https://fungo.test")
    from fungo_core.app import Deps
    deps = Deps(db=DB(str(tmp_path / "core.sqlite")), gk=FakeGK())
    return deps


@pytest.fixture
def published(monkeypatch):
    """Capture ntfy publications instead of sending them."""
    sent: list[dict] = []

    async def fake_publish(title, message, priority=3, actions=None, click=""):
        sent.append({"title": title, "message": message, "priority": priority, "actions": actions})
        return True

    from fungo_core import notify
    monkeypatch.setattr(notify, "publish", fake_publish)
    return sent
