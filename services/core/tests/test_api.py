from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from fungo_core.app import create_app
from fungo_core.notify import action_token


@pytest.fixture
def client(env):
    return TestClient(create_app(env, run_background=False))


SETUP = {"setup_token": "tok-123", "password": "correct horse", "language": "it",
         "profile_text": "My name is Davide.", "connector_modes": {"mail": "review"},
         "proactive": {"quiet_hours": {"start": "23:00", "end": "06:00"}}}


def test_protected_routes_need_a_session(client):
    for path in ("/api/cards", "/api/memory/profile", "/api/settings", "/api/actions", "/api/audit"):
        assert client.get(path).status_code == 401
    assert client.post("/api/chat", json={"message": "hi"}).status_code == 401


def test_wizard_flow(client, env):
    st = client.get("/api/setup/status").json()
    assert st == {**st, "setup_done": False, "needs_setup_token": True}
    assert client.post("/api/setup/complete", json={**SETUP, "setup_token": "nope"}).status_code == 403
    assert client.post("/api/setup/complete", json={**SETUP, "password": "short"}).status_code == 400
    r = client.post("/api/setup/complete", json=SETUP)
    assert r.status_code == 200 and "fungo_session" in r.cookies
    assert client.get("/api/me").json()["signed_in"] is True
    assert client.get("/api/settings").json()["proactive"]["quiet_hours"]["start"] == "23:00"
    assert "Davide" in client.get("/api/memory/profile").json()["text"]
    assert ("PUT", "/connectors/mail/mode", {"json": {"mode": "review"}}) in env.gk.admin_calls
    # the wizard cannot be run twice
    assert client.post("/api/setup/complete", json=SETUP).status_code == 403
    assert client.get("/api/setup/checks").status_code == 403


def test_login_logout_and_wrong_password(client):
    client.post("/api/setup/complete", json=SETUP)
    client.post("/api/logout")
    assert client.get("/api/cards").status_code == 401
    assert client.post("/api/login", json={"password": "wrong password"}).status_code == 401
    assert client.post("/api/login", json={"password": "correct horse"}).status_code == 200
    assert client.get("/api/cards").status_code == 200


def test_login_rate_limit(client):
    client.post("/api/setup/complete", json=SETUP)
    client.post("/api/logout")
    codes = [client.post("/api/login", json={"password": f"bad password {i}"}).status_code for i in range(8)]
    assert 429 in codes


def test_chat_sse_and_conversations(client, llm):
    client.post("/api/setup/complete", json=SETUP)
    llm.script = lambda req: {"content": "Hello there"}
    with client.stream("POST", "/api/chat", json={"message": "hi"}) as r:
        body = "".join(r.iter_text())
    assert "Hello th" in body and '"type": "done"' in body
    convs = client.get("/api/conversations").json()
    assert len(convs) == 1
    msgs = client.get(f"/api/conversations/{convs[0]['id']}").json()["messages"]
    assert msgs[-1]["meta"]["answered_by"] == "local"


def test_memory_edit_keeps_backup(client, env):
    client.post("/api/setup/complete", json=SETUP)
    assert client.put("/api/memory/profile", json={"text": "# Profile\nnew"}).status_code == 200
    assert list((env.memory.dir / ".backups").glob("PROFILE.*.md"))
    assert client.put("/api/memory/dreams", json={"text": "x"}).status_code == 404


def test_cards_feedback_and_dismiss(client, env):
    client.post("/api/setup/complete", json=SETUP)
    env.db.x("INSERT INTO cards(created_at,title,body,why,priority,source_event_ids_json,"
             "suggested_prompts_json) VALUES(1,'t','b','w',2,'[]','[\"Draft a reply\"]')")
    cards = client.get("/api/cards").json()
    assert cards[0]["suggested_prompts"] == ["Draft a reply"]
    assert client.post("/api/cards/1/feedback", json={"feedback": "useful"}).status_code == 200
    assert client.post("/api/cards/1/feedback", json={"feedback": "meh"}).status_code == 400
    client.post("/api/cards/1/dismiss")
    assert client.get("/api/cards").json() == []
    conv = client.post("/api/cards/1/ask").json()["conversation_id"]
    assert client.get(f"/api/conversations/{conv}").json()["messages"][0]["role"] == "assistant"


def test_ntfy_action_needs_scoped_token(client, env):
    client.post("/api/setup/complete", json=SETUP)
    env.db.x("INSERT INTO cards(created_at,title,body,why,priority,source_event_ids_json,"
             "suggested_prompts_json) VALUES(1,'t','b','w',2,'[]','[]')")
    client.cookies.clear()                                            # no session: token only
    assert client.post("/api/ntfy/useful/1").status_code == 401
    bad = {"authorization": f"Bearer {action_token('deny', 1)}"}       # token for another action
    assert client.post("/api/ntfy/useful/1", headers=bad).status_code == 401
    ok = {"authorization": f"Bearer {action_token('useful', 1)}"}
    assert client.post("/api/ntfy/useful/1", headers=ok).status_code == 200
    assert env.db.one("SELECT feedback FROM cards")["feedback"] == "useful"
    ap = {"authorization": f"Bearer {action_token('approve', 'abc')}"}
    assert client.post("/api/ntfy/approve/abc", headers=ap).status_code == 200
    assert env.gk.admin_calls[-1][:2] == ("POST", "/actions/abc/approve")


def test_internal_hook_requires_token(client, published):
    assert client.post("/internal/gatekeeper-event", json={"kind": "pending"}).status_code == 401
    r = client.post("/internal/gatekeeper-event", headers={"authorization": "Bearer internal-secret"},
                    json={"kind": "pending", "id": "a1", "summary": "Send an email to X"})
    assert r.status_code == 200
    assert published[0]["title"] == "Approval needed"
    assert [a["label"] for a in published[0]["actions"]] == ["Approve", "Deny"]


def test_http_client_does_not_log_urls():
    import logging

    from fungo_core import app  # noqa: F401

    assert not logging.getLogger("httpx").isEnabledFor(logging.INFO)
