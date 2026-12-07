from __future__ import annotations

import json

from fungo_core.collectors import Collectors, items


async def test_add_fact_dedupes_and_search_finds(env):
    assert env.memory.add_fact("The user's cat is called Biscotto")
    assert not env.memory.add_fact("the user's cat is called biscotto")
    await env.memory.reindex()
    hits = await env.memory.search("what is the cat called", 3)
    assert "Biscotto" in hits[0]["chunk"]


async def test_dreaming_adds_facts_from_conversations(env, llm):
    async for _ in env.agent.chat("I am learning Spanish on Tuesdays"):
        pass
    llm.script = lambda req: {"content": json.dumps({"facts": ["The user studies Spanish on Tuesdays"],
                                                     "diary": "Consolidated one fact."})}
    out = await env.memory.dream()
    assert out["facts"] == 1
    assert "Spanish" in env.memory.read("memory") and "Consolidated" in env.memory.read("dreams")
    assert (await env.memory.dream())["note"] == "nothing new"       # only new messages are used


def test_items_parses_structured_and_text():
    assert items({"data": {"result": [{"id": 1}]}}) == [{"id": 1}]
    assert items({"result": '{"id": 2}\n{"id": 3}'}) == [{"id": 2}, {"id": 3}]
    assert items({"result": '{\n  "id": 4,\n  "body": "x"\n}'}) == [{"id": 4, "body": "x"}]


async def test_mail_collector_dedupes_and_uses_background_only(env):
    env.gk.responses["mail__search_messages"] = {"data": {"result": [{"id": "m1"}, {"id": "m2"}]}}
    env.gk.responses["mail__get_message"] = {"data": {"result": {"id": "m1", "subject": "Hi",
                                                                 "from": "a@b.c", "body": "body"}}}
    col = Collectors(env.db, env.gk)
    assert await col.mail() == 2
    assert await col.mail() == 0
    assert {c[0] for c in env.gk.calls} == {"background"}
    ev = env.db.one("SELECT untrusted FROM events")
    assert ev["untrusted"] == 1


async def test_notes_first_run_is_baseline_only(env):
    env.gk.responses["notes__list_notes"] = {"data": {"result": ["a.md", "Fungo/own.md"]}}
    env.gk.responses["notes__read_note"] = {"result": "text v1"}
    col = Collectors(env.db, env.gk)
    await col.notes()
    assert env.db.one("SELECT COUNT(*) n FROM events WHERE processed_at IS NULL")["n"] == 0
    env.gk.responses["notes__read_note"] = {"result": "text v2"}
    await col.notes()
    assert env.db.one("SELECT COUNT(*) n FROM events WHERE processed_at IS NULL")["n"] == 1
    assert env.db.one("SELECT COUNT(*) n FROM events WHERE title LIKE 'Fungo/%'")["n"] == 0
