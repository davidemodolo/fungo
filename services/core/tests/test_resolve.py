from __future__ import annotations

import json

from fungo_core import resolve


def _mail(db, ext, sender, subject):
    db.x("INSERT INTO events(source,kind,external_id,title,payload_json) VALUES('mail','email',?,?,?)",
         (ext, subject, json.dumps({"from": sender, "subject": subject})))
    return db.one("SELECT id FROM events WHERE external_id=?", (ext,))["id"]


def _card(db, *event_ids):
    db.x("INSERT INTO cards(title,priority,source_event_ids_json) VALUES('c',2,?)", (json.dumps(event_ids),))
    return db.one("SELECT max(id) AS id FROM cards")["id"]


def _status(db, cid):
    return db.one("SELECT status FROM cards WHERE id=?", (cid,))["status"]


def test_reply_closes_the_card_of_the_mail_it_answers(env):
    db = env.db
    dinner = _card(db, _mail(db, "1", "Anna <anna@example.com>", "Cena sabato?"))
    invoice = _card(db, _mail(db, "2", "anna@example.com", "Fattura 2026/118"))
    other = _card(db, _mail(db, "3", "bob@example.com", "Cena sabato?"))
    assert resolve.after_action(db, "mail", "send_message",
                                {"to": "anna@example.com", "subject": "Re: Cena sabato?"}) == [dinner]
    assert [_status(db, c) for c in (dinner, invoice, other)] == ["done", "new", "new"]


def test_single_card_for_the_sender_is_closed_even_with_a_new_subject(env):
    db = env.db
    card = _card(db, _mail(db, "1", "anna@example.com", "Cena sabato?"))
    assert resolve.reply_sent(db, "Anna <anna@example.com>", "Sabato ci sono") == [card]


def test_other_actions_and_unknown_senders_close_nothing(env):
    db = env.db
    card = _card(db, _mail(db, "1", "anna@example.com", "Cena sabato?"))
    assert resolve.after_action(db, "calendar", "create_event", {"title": "x"}) == []
    assert resolve.reply_sent(db, "carl@example.com", "Re: Cena sabato?") == []
    assert _status(db, card) == "new"


def test_approving_a_reply_closes_its_card_and_hides_it(env):
    from fastapi.testclient import TestClient

    from fungo_core.app import create_app
    from tests.test_api import SETUP

    db = env.db
    card = _card(db, _mail(db, "1", "anna@example.com", "Cena sabato?"))
    action = {"connector": "mail", "tool": "send_message",
              "args": {"to": "anna@example.com", "subject": "Re: Cena sabato?", "body": "Ci sono"}}

    async def admin(method, path, **kw):
        env.gk.admin_calls.append((method, path, kw))
        if path == "/actions/a1/approve":
            return {"ok": True, "status": "executed"}
        return action if path == "/actions/a1" else []

    env.gk.admin = admin
    client = TestClient(create_app(env, run_background=False))
    client.post("/api/setup/complete", json=SETUP)
    assert card in [c["id"] for c in client.get("/api/cards").json()]
    assert client.post("/api/actions/a1/approve").json()["resolved_cards"] == [card]
    assert card not in [c["id"] for c in client.get("/api/cards").json()]
