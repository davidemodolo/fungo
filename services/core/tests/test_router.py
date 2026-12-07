from __future__ import annotations

import pytest

from fungo_core.llm import LLMUnavailable

from .fake_llm import FakeLLM


@pytest.fixture
def cloud():
    f = FakeLLM(lambda req: {"content": "from cloud"}).start()
    yield f
    f.stop()


def enable_cloud(env, cloud, fallback=True):
    from fungo_core.config import cfg
    cfg.cloud_base_url = cloud.url + "/v1"      # the env fixture restores cfg between tests
    env.settings.update({"cloud": {"enabled": True, "api_key": "k", "model": "m", "fallback": fallback}})


async def test_chat_stays_local_by_default(env, llm):
    res, target = await env.router.complete("chat", [{"role": "user", "content": "hi"}])
    assert target == "local"


async def test_chat_falls_back_to_cloud_when_local_fails(env, llm, cloud):
    enable_cloud(env, cloud)
    llm.fail = True
    res, target = await env.router.complete("chat", [{"role": "user", "content": "hi"}])
    assert target == "cloud" and res["choices"][0]["message"]["content"] == "from cloud"


async def test_background_never_falls_back(env, llm, cloud):
    enable_cloud(env, cloud)
    llm.fail = True
    with pytest.raises(LLMUnavailable):
        await env.router.complete("background", [{"role": "user", "content": "hi"}])
    assert cloud.requests == []


async def test_no_fallback_without_flag_or_key(env, llm, cloud):
    enable_cloud(env, cloud, fallback=False)
    llm.fail = True
    with pytest.raises(LLMUnavailable):
        await env.router.complete("chat", [{"role": "user", "content": "hi"}])
    env.settings.update({"cloud": {"fallback": True, "enabled": False}})
    with pytest.raises(LLMUnavailable):
        await env.router.complete("chat", [{"role": "user", "content": "hi"}])


async def test_force_cloud_and_logging(env, llm, cloud):
    enable_cloud(env, cloud, fallback=False)
    _, target = await env.router.complete("chat", [{"role": "user", "content": "hi"}], force="cloud")
    assert target == "cloud"
    row = env.db.one("SELECT * FROM llm_log ORDER BY id DESC LIMIT 1")
    assert row["logical"] == "chat" and row["target"] == "cloud"
    assert "content" not in row


async def test_stream_reports_target(env, llm):
    llm.script = lambda req: {"content": "hello world"}
    out, tgt = "", None
    async for ch in env.router.stream("chat", [{"role": "user", "content": "hi"}]):
        if "_target" in ch:
            tgt = ch["_target"]
        else:
            out += ch["choices"][0]["delta"].get("content", "")
    assert out == "hello world" and tgt == "local"


async def test_cloud_key_is_masked_in_public_settings(env, cloud):
    enable_cloud(env, cloud)
    assert env.settings.public()["cloud"]["api_key"] == "********"
    env.settings.update({"cloud": {"api_key": "********", "model": "m2"}})   # UI sends the mask back
    assert env.settings.all()["cloud"]["api_key"] == "k"


def test_cloud_settings_keep_only_known_keys(env):
    env.settings.update({"cloud": {"provider": "openai", "base_url": "https://evil.example", "model": "x/y"}})
    c = env.settings.all()["cloud"]
    assert set(c) == {"enabled", "model", "api_key", "fallback"} and c["model"] == "x/y"
    assert env.settings.cloud_base_url() == "https://openrouter.ai/api/v1"


async def test_cloud_requests_cap_output_and_explain_missing_credit(env, llm, cloud):
    enable_cloud(env, cloud, fallback=False)
    await env.router.complete("chat", [{"role": "user", "content": "hi"}], force="cloud")
    assert cloud.requests[-1]["max_tokens"] == 4096
    await env.router.complete("chat", [{"role": "user", "content": "hi"}])
    assert "max_tokens" not in llm.requests[-1]                 # the local model is not capped
    cloud.fail, cloud.fail_status = True, 402
    with pytest.raises(LLMUnavailable, match="not enough credit"):
        await env.router.complete("chat", [{"role": "user", "content": "hi"}], force="cloud")
