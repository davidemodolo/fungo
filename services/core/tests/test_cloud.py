from __future__ import annotations

import httpx
import pytest

from fungo_core import cloud

MODELS = {"data": [
    {"id": "anthropic/claude-sonnet-5.5", "supported_parameters": ["tools"],
     "architecture": {"input_modalities": ["text", "image"]}},
    {"id": "some/no-tools", "supported_parameters": [], "architecture": {}},
]}


@pytest.fixture
def openrouter(monkeypatch):
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append((req.url.path, req.headers.get("authorization")))
        if req.url.path.endswith("/key"):
            auth = req.headers.get("authorization")
            left = 0 if auth == "Bearer sk-or-empty" else 4.5
            return httpx.Response(200 if auth in ("Bearer sk-or-good", "Bearer sk-or-empty") else 401,
                                  json={"data": {"limit_remaining": left}})
        return httpx.Response(200, json=MODELS)

    real = httpx.AsyncClient
    monkeypatch.setattr(cloud.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    return seen


async def test_good_key_and_model(openrouter):
    r = await cloud.check("sk-or-good", "anthropic/claude-sonnet-5.5")
    assert r == {"ok": True, "model": "anthropic/claude-sonnet-5.5", "remaining": 4.5, "vision": True}
    assert openrouter[0] == ("/api/v1/key", "Bearer sk-or-good")


@pytest.mark.parametrize("key,model,words", [
    ("sk-or-bad", "anthropic/claude-sonnet-5.5", "refused this key"),
    ("sk-or-good", "nobody/nothing", "no model called"),
    ("sk-or-good", "some/no-tools", "cannot use tools"),
    ("", "anthropic/claude-sonnet-5.5", "Paste your OpenRouter API key"),
    ("sk-or-empty", "anthropic/claude-sonnet-5.5", "no credit left"),
])
async def test_problems_are_explained(openrouter, key, model, words):
    r = await cloud.check(key, model)
    assert r["ok"] is False and words in r["error"]
