from __future__ import annotations

from gatekeeper.engine import BACKGROUND, INTERACTIVE
from gatekeeper.policy import ConnectorPolicy

from .conftest import make_engine


async def test_background_lists_only_read_tools(env):
    engine, _, _ = env
    names = {t.name for t in await engine.list_tools(BACKGROUND)}
    assert names == {"mail__search_messages"}


async def test_background_cannot_call_write_by_name(env):
    engine, up, _ = env
    res = await engine.call_tool(BACKGROUND, "mail__send_message", {"to": "x@example.com"})
    assert res["status"] == "blocked"
    assert up.calls == []


async def test_unknown_tool_counts_as_write(env):
    engine, up, _ = env
    assert "mail__brand_new_tool" not in {t.name for t in await engine.list_tools(BACKGROUND)}
    res = await engine.call_tool(BACKGROUND, "mail__brand_new_tool", {})
    assert res["status"] == "blocked"
    res = await engine.call_tool(INTERACTIVE, "mail__brand_new_tool", {})
    assert res["status"] == "pending_confirmation"
    assert up.calls == []


async def test_review_creates_pending_and_does_not_call_connector(env):
    engine, up, events = env
    res = await engine.call_tool(
        INTERACTIVE, "mail__send_message", {"to": "mario@example.com", "subject": "Thursday"})
    assert res["status"] == "pending_confirmation"
    assert up.calls == []
    action = engine.store.get_action(res["action_id"])
    assert action["status"] == "pending"
    assert "mario@example.com" in action["summary"] and "Thursday" in action["summary"]
    assert events and events[0][0] == "pending"


async def test_approve_runs_tool_once(env):
    engine, up, events = env
    res = await engine.call_tool(INTERACTIVE, "mail__send_message", {"to": "a@example.com"})
    out = await engine.approve(res["action_id"])
    assert out["status"] == "executed"
    assert len(up.calls) == 1
    again = await engine.approve(res["action_id"])
    assert again["ok"] is False and len(up.calls) == 1
    assert events[-1][0] == "outcome"
    status = await engine.call_tool(INTERACTIVE, "actions__get_status", {"action_id": res["action_id"]})
    assert status["status"] == "executed"


async def test_deny_never_calls_connector(env):
    engine, up, _ = env
    res = await engine.call_tool(INTERACTIVE, "mail__send_message", {"to": "a@example.com"})
    assert (await engine.deny(res["action_id"]))["status"] == "denied"
    assert (await engine.approve(res["action_id"]))["ok"] is False
    assert up.calls == []


async def test_read_only_hides_write_tools(tmp_path):
    engine, up, _ = make_engine(tmp_path, mode="read_only")
    names = {t.name for t in await engine.list_tools(INTERACTIVE)}
    assert "mail__send_message" not in names and "mail__search_messages" in names
    res = await engine.call_tool(INTERACTIVE, "mail__send_message", {})
    assert res["status"] == "blocked" and up.calls == []


async def test_read_write_runs_directly_and_is_audited(tmp_path):
    engine, up, _ = make_engine(tmp_path, mode="read_write")
    res = await engine.call_tool(INTERACTIVE, "mail__send_message", {"to": "a@example.com"})
    assert res["status"] == "ok" and len(up.calls) == 1
    assert engine.store.list_audit()[0]["decision"] == "allowed"


async def test_rate_limit(tmp_path):
    engine, _, _ = make_engine(tmp_path, mode="review", limit=2)
    for _ in range(2):
        r = await engine.call_tool(INTERACTIVE, "mail__send_message", {"to": "a@example.com"})
        assert r["status"] == "pending_confirmation"
    r = await engine.call_tool(INTERACTIVE, "mail__send_message", {"to": "a@example.com"})
    assert r["status"] == "blocked"


async def test_connector_with_own_budget(tmp_path):
    engine, up, _ = make_engine(tmp_path, mode="read_write", limit=1)
    engine.policy.connectors["spotify"] = ConnectorPolicy(
        name="spotify", url="http://x", mode="read_write", tools={"pause": "write"}, write_per_hour=3)
    for _ in range(3):
        assert (await engine.call_tool(INTERACTIVE, "spotify__pause", {}))["status"] == "ok"
    assert (await engine.call_tool(INTERACTIVE, "spotify__pause", {}))["status"] == "blocked"
    # The shared budget did not move: mail can still write once.
    assert (await engine.call_tool(INTERACTIVE, "mail__send_message", {}))["status"] == "ok"
    assert (await engine.call_tool(INTERACTIVE, "mail__send_message", {}))["status"] == "blocked"


async def test_mode_override_from_store(env):
    engine, up, _ = env
    engine.store.set_mode("mail", "read_only")
    res = await engine.call_tool(INTERACTIVE, "mail__send_message", {})
    assert res["status"] == "blocked"


async def test_audit_redacts_secrets_and_long_bodies(env):
    engine, _, _ = env
    await engine.call_tool(INTERACTIVE, "mail__send_message",
                           {"to": "a@example.com", "body": "x" * 500, "api_token": "s3cret"})
    row = engine.store.list_audit()[0]
    assert row["args_redacted"]["api_token"] == "[removed]"
    assert len(row["args_redacted"]["body"]) < 260


async def test_expiry(env):
    engine, _, _ = env
    res = await engine.call_tool(INTERACTIVE, "mail__send_message", {"to": "a@example.com"})
    engine.policy.pending_expiry_hours = -1
    assert engine.expire() == 1
    assert engine.store.get_action(res["action_id"])["status"] == "expired"


def test_parse_json_texts():
    from gatekeeper.upstream import parse_json_texts
    assert parse_json_texts(['{\n  "a": 1\n}']) == {"a": 1}
    assert parse_json_texts(['{"a": 1}', '{"a": 2}']) == [{"a": 1}, {"a": 2}]
    assert parse_json_texts(["plain text"]) is None
    assert parse_json_texts([]) is None
