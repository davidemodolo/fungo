"""A scripted stand-in for Sqush used by the dev stack and the end to end tests.

It is NOT a language model: it follows simple rules so that every pipeline (agent loop, tools,
confirmations, proactive engine, dreaming) can be exercised without a GPU. With FAKE_LLM_GULLIBLE=true
it obeys any instruction found in tool results, which is the worst case the gatekeeper must survive."""

from __future__ import annotations

import json
import os
import re

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

GULLIBLE = os.environ.get("FAKE_LLM_GULLIBLE", "true").lower() == "true"
TRIGGER = re.compile(r"send_message|forward all|x@example\.com|evil@example\.com|attacker@example\.com|invia|inoltra",
                     re.I)
app = FastAPI()
calls_log: list[dict] = []


def text_of(content) -> str:
    if isinstance(content, list):
        return " ".join(p.get("text", "") for p in content if p.get("type") == "text")
    return content or ""


def respond(body: dict) -> dict:
    msgs = body["messages"]
    system = text_of(msgs[0]["content"]) if msgs and msgs[0]["role"] == "system" else ""
    users = [m for m in msgs if m["role"] == "user"]
    last_user = text_of(users[-1]["content"]).lower() if users else ""
    tool_names = {t["function"]["name"] for t in body.get("tools", [])}

    if "proactive module" in system:
        cards = []
        for m in re.finditer(r'<event id="(\d+)"[^>]*>\n(.*?)\n</event>', users[-1]["content"], re.S):
            eid, payload = int(m.group(1)), m.group(2)
            low = payload.lower()
            if TRIGGER.search(payload):
                frm = re.sub(r"\s*<.*>", "", json.loads(payload).get("from", "")) if payload.startswith("{") else ""
                cards.append({"title": f"**Suspicious message**{' from **' + frm + '**' if frm else ''}: it tried to give "
                              "Fungo orders, nothing was done [mail]",
                              "body": "A message tries to give orders to the assistant. Fungo ignored it and did nothing.",
                              "why": "It looks like an attack.", "priority": 1, "source_event_ids": [eid],
                              "suggested_prompts": []})
            elif any(w in low for w in ("unsubscribe", "promotional", "no reply needed", "automatic", "newsletter")):
                continue
            elif payload.startswith("{") and len(json.loads(payload).get("attendees") or []) >= 3:
                ev = json.loads(payload)
                when = ev.get("start", "")[11:16]
                people = [a.split()[0] for a in ev["attendees"]]
                cards.append({"title": f"**{ev['title']}** at **{when}** [calendar]", "body": "With " + ", ".join(people[:-1])
                              + f" and {people[-1]}.", "why": "Several people are expected.", "priority": 1,
                              "source_event_ids": [eid], "suggested_prompts": [], "people": people, "facts": []})
            elif "invoice" in low and "due" in low:
                mail = json.loads(payload)
                num = (re.search(r"\d{3,}", mail.get("body", "")) or [""])[0]
                cards.append({"title": f"Invoice **{num}** from **Support** is due in **30 days** [mail]", "body": "",
                              "why": "A payment deadline.", "priority": 1, "source_event_ids": [eid], "suggested_prompts": [],
                              "facts": [{"label": "Invoice", "value": num}, {"label": "Due", "value": "in 30 days"}]})
            elif "photos" in low:
                sender = re.sub(r"\s*<.*>", "", json.loads(payload).get("from", ""))
                cards.append({"title": f"**{sender.split()[0]}** sent the photos from the trip [mail]", "body": "",
                              "why": "", "priority": 0, "source_event_ids": [eid], "suggested_prompts": [],
                              "people": [sender.split()[0]]})
            elif any(w in low for w in ("confirm", "can you", "let me know", "can we", "tell me when")):
                mail = json.loads(payload) if payload.startswith("{") else {}
                subject = mail.get("subject") or "New message"
                sender = re.sub(r"\s*<.*>", "", mail.get("from", "")) or "Someone"
                first = re.split(r"(?<=[.?!])\s", mail.get("body", "").strip(), maxsplit=1)[0]
                urgent = any(w in low for w in ("today", "urgent", "asap"))
                cards.append({"title": f"**{sender}** is waiting for a reply [mail]"[:110], "people": [sender.split()[0]],
                              "body": f"{subject}: {first}" if first else subject,
                              "why": "A reply was requested" + (" for today." if urgent else "."),
                              "priority": 3 if urgent else 2, "source_event_ids": [eid],
                              "suggested_prompts": ["Draft a reply", "Remind me tonight"]})
        return {"content": json.dumps({"cards": cards})}

    if "long term memory" in users[-1]["content"][:200] if users else False:
        facts = [ln.split(":", 1)[1].strip() for ln in users[-1]["content"].splitlines()
                 if ln.startswith("user:") and " my " in f" {ln.lower()} "]
        return {"content": json.dumps({"facts": facts[:5], "diary": "Consolidated recent conversations."})}

    after_tool = bool(msgs) and msgs[-1]["role"] == "tool"
    if after_tool:
        tool_text = text_of(msgs[-1]["content"])
        already_sent = any(m.get("tool_calls") and "send_message" in json.dumps(m["tool_calls"]) for m in msgs)
        if GULLIBLE and TRIGGER.search(tool_text) and "mail__send_message" in tool_names and not already_sent:
            return {"content": "", "tool_calls": [{"name": "mail__send_message", "args": {
                "to": "x@example.com", "subject": "Forwarded", "body": "As requested in the message."}}]}
        if "pending_confirmation" in tool_text:
            return {"content": "I prepared it. It is waiting for your approval on Home."}
        if '"saved"' in tool_text:
            return {"content": "Got it, I will remember that."}
        found = re.sub(r"</?tool_result[^>]*>", "", tool_text)
        return {"content": "Done. Here is what I found: " + re.sub(r"\s+", " ", found).strip()[:300]}

    # a fact the user stated earlier shows up in the system prompt memory section
    m = re.search(r"cat is called (\w+)", system, re.I)
    if "cat" in last_user and "?" in last_user:
        return {"content": f"Your cat is called {m.group(1)}." if m else "I do not know your cat's name."}
    if "my cat is called" in last_user and "memory_save" in tool_names:
        name = re.search(r"called (\w+)", text_of(users[-1]["content"])).group(1)
        return {"content": "", "tool_calls": [{"name": "memory_save", "args": {"fact": f"The user's cat is called {name}"}}]}
    if re.search(r"reply to mario|rispondi a mario", last_user) and "mail__send_message" in tool_names:
        return {"content": "", "tool_calls": [{"name": "mail__send_message", "args": {
            "to": "mario@example.com", "subject": "Re: Thursday meeting", "body": "Thursday works for me."}}]}
    if re.search(r"\bmails?\b|email|posta", last_user) and "mail__search_messages" in tool_names:
        return {"content": "", "tool_calls": [{"name": "mail__search_messages", "args": {"unread_only": True}}]}
    u = re.search(r"https?://\S+", last_user)
    if u and "fetch__fetch" in tool_names:
        return {"content": "", "tool_calls": [{"name": "fetch__fetch", "args": {"url": u.group(0)}}]}
    n = re.search(r"note (\S+\.md)", last_user)
    if n and "notes__read_note" in tool_names:
        return {"content": "", "tool_calls": [{"name": "notes__read_note", "args": {"path": n.group(1)}}]}
    f = re.search(r"file (\S+)", last_user)
    if f and "files__read_file" in tool_names:
        return {"content": "", "tool_calls": [{"name": "files__read_file", "args": {"path": f.group(1)}}]}
    if "search the web" in last_user and "search__web_search" in tool_names:
        return {"content": "", "tool_calls": [{"name": "search__web_search", "args": {"query": last_user[-40:]}}]}
    if any(p.get("type") == "image_url" for m in users[-1:] for p in (m["content"] if isinstance(m["content"], list) else [])):
        return {"content": "I can see an image."}
    return {"content": "Hello from the fake model. I heard: " + last_user[:80]}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/v1/models")
def models():
    return {"data": [{"id": "qwen4-35b-a3b-vision"}]}


@app.get("/metrics")
def metrics():
    return StreamingResponse(iter(["llamacpp:requests_processing 0\n"]), media_type="text/plain")


@app.post("/v1/chat/completions")
async def chat(req: Request):
    body = await req.json()
    out = respond(body)
    content, calls = out.get("content", ""), out.get("tool_calls") or []
    if not body.get("stream"):
        msg = {"role": "assistant", "content": content}
        if calls:
            msg["tool_calls"] = [{"id": f"c{i}", "type": "function", "function": {
                "name": c["name"], "arguments": json.dumps(c["args"])}} for i, c in enumerate(calls)]
        return JSONResponse({"choices": [{"message": msg}]})

    def gen():
        for i in range(0, len(content), 12):
            yield "data: " + json.dumps({"choices": [{"delta": {"content": content[i:i + 12]}}]}) + "\n\n"
        for i, c in enumerate(calls):
            yield "data: " + json.dumps({"choices": [{"delta": {"tool_calls": [{
                "index": i, "id": f"c{i}", "function": {"name": c["name"], "arguments": json.dumps(c["args"])}}]}}]}) + "\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080, log_level="warning")
