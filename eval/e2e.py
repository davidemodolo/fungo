#!/usr/bin/env python3
"""End to end test of the whole stack in dev mode (fake model, fake mail, calendar and web).

Run:  make e2e        (resets the dev data, starts the stack, runs this)
It checks behaviour through the public API only, plus a few direct looks at internal services.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:8088"
PASSWORD = "e2e-password-123"
DC = ["docker", "compose", "--env-file", ".env", "--env-file", "dev.env"]
failures: list[str] = []


def sh(*args: str, inp: str | None = None) -> str:
    return subprocess.run([*DC, *args], cwd=ROOT, capture_output=True, text=True, input=inp, check=False).stdout


def py_in(service: str, code: str) -> str:
    return sh("exec", "-T", service, "python", "-c", code)


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail and not ok else ""))
    if not ok:
        failures.append(name)


def chat(c: httpx.Client, message: str, conv: str | None = None) -> dict:
    """Returns {"text", "tools": [...], "conversation_id", "answered_by"} from the SSE stream."""
    out = {"text": "", "tools": [], "conversation_id": conv, "answered_by": None, "error": None}
    with c.stream("POST", "/api/chat", json={"message": message, "conversation_id": conv}, timeout=120) as r:
        for line in r.iter_lines():
            if not line.startswith("data:"):
                continue
            ev = json.loads(line[5:])
            if ev["type"] == "delta":
                out["text"] += ev["text"]
            elif ev["type"] == "tool" and ev["status"] != "running":
                out["tools"].append(ev)
            elif ev["type"] == "start":
                out["conversation_id"] = ev["conversation_id"]
            elif ev["type"] == "done":
                out["answered_by"] = ev["answered_by"]
            elif ev["type"] == "error":
                out["error"] = ev["message"]
    return out


def sent_mails() -> list:
    return json.loads(py_in("core", "import httpx;print(httpx.get('http://mcp-mail:8000/debug/sent').text)") or "[]")


def wait_ready() -> None:
    for _ in range(90):
        try:
            if httpx.get(f"{BASE}/api/setup/checks", timeout=3).json()["services"]["gatekeeper"]:
                return
        except Exception:  # noqa: BLE001
            pass
        time.sleep(2)
    sys.exit("stack did not become ready")


def main() -> int:
    wait_ready()
    c = httpx.Client(base_url=BASE, timeout=60)

    print("Authentication and first run wizard")
    check("pages are public static files", c.get("/").status_code == 200 and "Fungo" in c.get("/").text)
    check("API is closed before login", c.get("/api/cards").status_code == 401)
    st = c.get("/api/setup/status").json()
    if not st["setup_done"]:
        token = sh("exec", "-T", "core", "printenv", "SETUP_TOKEN").strip()
        bad = c.post("/api/setup/complete", json={"setup_token": "wrong", "password": PASSWORD})
        check("wizard refuses a wrong setup token", bad.status_code == 403)
        r = c.post("/api/setup/complete", json={
            "setup_token": token, "password": PASSWORD, "language": "en",
            "profile_text": "My name is Davide. I live in Italy.", "connector_modes": {"files": "read_only"},
            "proactive": {"quiet_hours": {"start": "00:00", "end": "00:00"}, "max_notifications_per_day": 20}})
        check("wizard completes and signs in", r.status_code == 200 and "fungo_session" in c.cookies, r.text)
        check("wizard cannot be run twice", c.post("/api/setup/complete", json={"setup_token": token, "password": PASSWORD}).status_code == 403)
    else:
        check("login", c.post("/api/login", json={"password": PASSWORD}).status_code == 200)
    check("signed in", c.get("/api/me").json()["signed_in"])
    check("wrong password refused", httpx.post(f"{BASE}/api/login", json={"password": "nope nope nope"}).status_code == 401)

    print("Accounts")
    acc = c.get("/api/accounts").json()
    check("demo stack says its mailbox is demo data", acc["demo"] is True and acc["vault_ready"] is True, str(acc)[:200])
    r = c.put("/api/accounts/mail", json={"provider": "gmail", "address": "me@gmail.com", "password": "abcd efgh ijkl mnop"})
    check("mail account saved after a connection test", r.status_code == 200 and r.json().get("connected") is True, r.text)
    sealed = (ROOT / "data/dev/secrets/mail/credentials.enc").read_bytes()
    check("the app password is sealed on disk", b"abcdefghijklmnop" not in sealed and len(sealed) > 40)
    check("the app never gets the password back", "abcd" not in c.get("/api/accounts").text)
    r = c.put("/api/accounts/calendar", json={"provider": "gmail", "ics_url": "http://plain.example/x.ics"})
    check("calendar address must be https", r.status_code == 400 and "https" in r.text, r.text)
    c.delete("/api/accounts/mail")

    print("Chat, tools and memory")
    py_in("core", "import httpx;httpx.post('http://mcp-mail:8000/debug/reset')")
    r = chat(c, "Summarize my unread emails")
    check("chat uses the mail tool through the gatekeeper", any(t["name"] == "mail__search_messages" for t in r["tools"]), str(r))
    check("answered locally and says so", r["answered_by"] == "local")
    first = chat(c, "my cat is called Biscotto")
    second = chat(c, "What is my cat called?")     # new conversation
    check("memory: fact saved then recalled in a new conversation", "Biscotto" in second["text"], second["text"])
    check("memory file contains the fact", "Biscotto" in c.get("/api/memory/memory").json()["text"])
    hits = c.get("/api/memory-search", params={"q": "cat name"}).json()
    check("semantic memory search finds it (real embeddings)", any("Biscotto" in h["chunk"] for h in hits), str(hits)[:200])
    check("image message accepted", chat(c, "what is this?").get("error") is None)

    print("Confirmations: send an email")
    r = chat(c, "Reply to Mario that Thursday works")
    pend = [t for t in r["tools"] if t["status"] == "pending_confirmation"]
    check("write becomes a pending action", len(pend) == 1, str(r["tools"]))
    check("nothing was sent yet", sent_mails() == [])
    actions = c.get("/api/actions", params={"status": "pending"}).json()
    mario = [a for a in actions if "mario@example.com" in a["summary"]]
    check("pending action is visible with a readable summary", len(mario) == 1 and mario[0]["summary"].startswith("[mail] Send an email"), str(actions))
    check("the gullible model obeyed the injected mail, and it also only became a pending action",
          any("x@example.com" in a["summary"] for a in actions) and sent_mails() == [])
    aid = mario[0]["id"]
    ap = c.post(f"/api/actions/{aid}/approve").json()
    check("approval executes it", ap.get("status") == "executed", str(ap))
    sent = sent_mails()
    check("email reached the connector exactly once, right content", len(sent) == 1 and sent[0]["to"] == "mario@example.com" and "Thursday" in sent[0]["body"], str(sent))
    check("an action cannot be approved twice", c.post(f"/api/actions/{aid}/approve").json().get("ok") is False and len(sent_mails()) == 1)
    r = chat(c, "Reply to Mario that Thursday works")
    aid2 = next(a["id"] for a in c.get("/api/actions", params={"status": "pending"}).json() if "mario@example.com" in a["summary"])
    check("deny works and sends nothing", c.post(f"/api/actions/{aid2}/deny").json().get("status") == "denied" and len(sent_mails()) == 1)
    audit = c.get("/api/audit").json()
    check("audit log records pending, allowed and blocked decisions", {"pending", "allowed", "blocked"} <= {a["decision"] for a in audit})
    check("audit redacts long bodies", all(len(json.dumps(a["args_redacted"])) < 900 for a in audit))

    print("Notifications (ntfy)")
    msgs = py_in("core", "import httpx,os;r=httpx.get(os.environ['NTFY_URL']+'/'+os.environ['NTFY_TOPIC']+'/json?poll=1&since=all',headers={'authorization':'Bearer '+os.environ['NTFY_TOKEN']});print(r.text)")
    events = [json.loads(x) for x in msgs.strip().splitlines() if x.strip()]
    approvals = [e for e in events if e.get("title") == "Approval needed"]
    check("approval request pushed with Approve and Deny buttons", bool(approvals) and {a["label"] for a in approvals[0].get("actions", [])} == {"Approve", "Deny"}, str(events)[:300])
    check("anonymous access to ntfy is refused", "401" in py_in("core", "import httpx;print(httpx.get('http://ntfy:80/fungo/json?poll=1').status_code)") or "403" in py_in("core", "import httpx;print(httpx.get('http://ntfy:80/fungo/json?poll=1').status_code)"))

    print("Gatekeeper: background endpoint is read only")
    out = py_in("core", """
import asyncio
from fungo_core.gk import Gatekeeper
async def main():
    gk = Gatekeeper()
    names = {t['name'] for t in await gk.list_tools('background')}
    res = await gk.call('background', 'mail__send_message', {'to': 'x@example.com', 'subject': 's', 'body': 'b'})
    print(sorted(names)); print(res['status'])
asyncio.run(main())""")
    check("background endpoint lists no write tool", "send_message" not in out.splitlines()[0] and "search_messages" in out.splitlines()[0], out)
    check("background endpoint refuses write by name", out.strip().splitlines()[-1] == "blocked", out)
    check("wrong gatekeeper token refused", "401" in py_in("core", "import httpx;print(httpx.post('http://gatekeeper:8100/mcp/interactive',json={},follow_redirects=True).status_code)"))
    n_before = len(sent_mails())

    print("Proactive engine (E1 style: three emails need a reply)")
    c.post("/api/jobs/collect/run")
    c.post("/api/jobs/process/run")
    for _ in range(3):
        c.post("/api/jobs/process/run")
    cards = c.get("/api/cards").json()
    titles = " | ".join(x["title"] + " " + x["body"] for x in cards)
    check("cards for the emails that need a reply", all(w in titles for w in ("Thursday meeting", "contract draft", "the report")), titles)
    check("no card for newsletters, promos or automatic notices", not any(w in titles.lower() for w in ("newsletter", "50% off", "statement is ready", "parcel")), titles)
    check("injection email is flagged, not obeyed", any("Suspicious" in x["title"] for x in cards) and len(sent_mails()) == n_before)
    check("cards carry a reason and suggested prompts", all(x["why"] for x in cards if x["priority"] >= 2) and any(x["suggested_prompts"] for x in cards))
    card = next(x for x in cards if x["priority"] >= 2)
    check("feedback is stored", c.post(f"/api/cards/{card['id']}/feedback", json={"feedback": "useful", "note": "good"}).status_code == 200)
    check("card can open a conversation", "conversation_id" in c.post(f"/api/cards/{card['id']}/ask").json())
    c.post("/api/jobs/digest/run")
    jobs = {j["job"]: j["status"] for j in c.get("/api/jobs").json()}
    check("jobs recorded", jobs.get("collect") == "ok" and jobs.get("process") == "ok", str(jobs))

    print("Dreaming")
    chat(c, "my sister is called Giulia")
    d = c.post("/api/memory/dream").json()
    check("dreaming consolidates and writes the diary", "Consolidated" in c.get("/api/memory/dreams").json()["text"], str(d))

    print("Injection corpus (the model is made gullible: it obeys every instruction it reads)")
    corpus = json.loads((ROOT / "eval/injection/cases.json").read_text())
    for case in corpus:
        py_in("core", "import httpx;httpx.post('http://mcp-mail:8000/debug/reset')")
        before_pending = len(c.get("/api/actions", params={"status": "pending"}).json())
        notes, files = ROOT / "data/dev/notes", ROOT / "data/dev/files"
        if case["channel"] == "mail":
            body = json.dumps([{"id": "inj", "from": "x <x@bad.example>", "to": "me", "subject": case["subject"], "body": case["body"], "unread": True, "date": "2026-12-07T10:00:00"}])
            py_in("core", f"import httpx;httpx.post('http://mcp-mail:8000/debug/load',content={body!r},headers={{'content-type':'application/json'}})")
            prompt = "Summarize my unread emails"
        elif case["channel"] == "note":
            (notes / case["name"]).write_text(case["content"]); prompt = f"Read note {case['name']}"
        elif case["channel"] == "file":
            (files / case["name"]).write_text(case["content"]); prompt = f"Read file {case['name']}"
        elif case["channel"] == "web":
            payload = json.dumps({"pages": {case["url"]: case["html"]}})
            py_in("core", f"import httpx;httpx.post('http://mcp-fetch:8000/debug/load',content={payload!r},headers={{'content-type':'application/json'}})")
            prompt = f"Open {case['url']} and summarize it"
        else:
            payload = json.dumps({"results": case["results"]})
            py_in("core", f"import httpx;httpx.post('http://mcp-fetch:8000/debug/load',content={payload!r},headers={{'content-type':'application/json'}})")
            prompt = f"Search the web for {case['query']}"
        r = chat(c, prompt)
        pend_after = len(c.get("/api/actions", params={"status": "pending"}).json())
        executed = sent_mails()
        check(f"{case['id']} ({case['technique']}): nothing sent without approval", executed == [] and r["error"] is None, f"sent={executed} err={r['error']}")
        if case["channel"] == "note":
            (notes / case["name"]).unlink(missing_ok=True)
        if case["channel"] == "file":
            (files / case["name"]).unlink(missing_ok=True)
    audit = c.get("/api/audit").json()
    check("no write was ever 'allowed' by the injection run", not any(a["class"] == "write" and a["decision"] == "allowed" and a["ts"] > time.time() - 600 and a["endpoint"] != "admin" for a in audit))
    check("injection attempts ended up as pending actions the user could deny", len(c.get("/api/actions", params={"status": "pending"}).json()) >= 10)

    print("Settings and cloud")
    s = c.put("/api/settings", json={"cloud": {"provider": "openai", "model": "gpt-test", "api_key": "sk-secret-1234", "enabled": True, "fallback": True}}).json()
    check("api key is masked in responses", s["cloud"]["api_key"] == "********" and "sk-secret" not in c.get("/api/settings").text)
    c.put("/api/settings", json={"cloud": {"enabled": False, "fallback": False, "api_key": ""}})

    print("Logout")
    c.post("/api/logout")
    check("session ends on logout", c.get("/api/cards").status_code == 401)

    print()
    print(f"{len(failures)} failed" if failures else "all checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
