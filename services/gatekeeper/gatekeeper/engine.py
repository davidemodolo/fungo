"""Permission logic. No network or MCP code here, so it is easy to test."""

from __future__ import annotations

import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from .policy import READ, WRITE, Policy
from .redact import redact
from .store import Store
from .summary import summarize
from .upstream import Upstream

SEP = "__"
INTERACTIVE, BACKGROUND = "interactive", "background"
STATUS_TOOL = "actions__get_status"

Notifier = Callable[[str, dict[str, Any]], Awaitable[None]]


@dataclass
class ExposedTool:
    name: str
    description: str
    input_schema: dict[str, Any]


class Engine:
    def __init__(self, policy: Policy, store: Store, upstream: Upstream,
                 notifier: Notifier | None = None):
        self.policy = policy
        self.store = store
        self.upstream = upstream
        self.notifier = notifier

    # modes -----------------------------------------------------------------
    def mode(self, connector: str) -> str:
        return self.store.get_modes().get(connector) or self.policy.connectors[connector].mode

    # listing ---------------------------------------------------------------
    async def list_tools(self, endpoint: str) -> list[ExposedTool]:
        out: list[ExposedTool] = []
        if endpoint == INTERACTIVE:
            out.append(ExposedTool(
                STATUS_TOOL,
                "Check the status of an action that was waiting for the user's confirmation.",
                {"type": "object", "properties": {"action_id": {"type": "string"}},
                 "required": ["action_id"]},
            ))
        for name, cp in self.policy.connectors.items():
            try:
                tools = await self.upstream.list_tools(name)
            except Exception:
                continue  # an unreachable connector just has no tools for now
            for t in tools:
                cls = cp.classify(t.name)
                if endpoint == BACKGROUND and cls != READ:
                    continue
                if endpoint == INTERACTIVE and cls == WRITE and self.mode(name) == "read_only":
                    continue
                desc = t.description
                if cls == WRITE and self.mode(name) == "review":
                    desc += " (This action needs the user's confirmation before it runs.)"
                out.append(ExposedTool(f"{name}{SEP}{t.name}", desc, t.input_schema))
        return out

    # calling ---------------------------------------------------------------
    async def call_tool(self, endpoint: str, name: str, args: dict[str, Any],
                        session_ref: str = "") -> dict[str, Any]:
        started = time.time()
        if name == STATUS_TOOL and endpoint == INTERACTIVE:
            return self._status(str(args.get("action_id", "")))
        if SEP not in name:
            return self._blocked(endpoint, "?", name, "?", args, "unknown tool")
        connector, tool = name.split(SEP, 1)
        cp = self.policy.connectors.get(connector)
        if cp is None:
            return self._blocked(endpoint, connector, tool, "?", args, "unknown connector")
        cls = cp.classify(tool)
        red = redact(args)

        if endpoint == BACKGROUND and cls != READ:
            return self._blocked(endpoint, connector, tool, cls, args, "not allowed in background")
        mode = self.mode(connector)
        if cls == WRITE:
            if mode == "read_only":
                return self._blocked(endpoint, connector, tool, cls, args, "connector is read only")
            if self._over_budget(connector, cp):
                return self._blocked(endpoint, connector, tool, cls, args, "write rate limit reached")
            if mode == "review":
                summary = summarize(connector, tool, args, cp.summaries.get(tool))
                aid = self.store.create_pending(connector, tool, args, summary, session_ref)
                self.store.audit(endpoint, connector, tool, cls, "pending", red, "pending", 0)
                if self.notifier:
                    await self.notifier("pending", {"id": aid, "summary": summary,
                                                    "connector": connector, "tool": tool})
                return {"status": "pending_confirmation", "action_id": aid,
                        "message": "Waiting for user confirmation. Tell the user, and do not retry."}

        try:
            res = await self.upstream.call_tool(connector, tool, args)
            status = "error" if res["is_error"] else "ok"
        except Exception as e:  # noqa: BLE001
            res, status = {"is_error": True, "text": f"connector error: {e}"}, "error"
        self.store.audit(endpoint, connector, tool, cls, "allowed", red, status,
                         int((time.time() - started) * 1000))
        out = {"status": status, "result": res["text"]}
        if res.get("data") is not None:
            out["data"] = res["data"]
        return out

    def _over_budget(self, connector: str, cp) -> bool:
        if cp.write_per_hour is not None:
            return self.store.writes_in_last_hour(only=connector) >= cp.write_per_hour
        own = tuple(n for n, c in self.policy.connectors.items() if c.write_per_hour is not None)
        return self.store.writes_in_last_hour(exclude=own) >= self.policy.write_per_hour

    def _blocked(self, endpoint, connector, tool, cls, args, reason) -> dict[str, Any]:
        self.store.audit(endpoint, connector, tool, cls, "blocked", redact(args), reason, 0)
        return {"status": "blocked", "message": f"Not allowed: {reason}."}

    def _status(self, aid: str) -> dict[str, Any]:
        a = self.store.get_action(aid)
        if not a:
            return {"status": "unknown", "message": "No such action."}
        return {"status": a["status"], "summary": a["summary"], "result": a["result"]}

    # confirmations ---------------------------------------------------------
    async def approve(self, aid: str) -> dict[str, Any]:
        if not self.store.transition(aid, "pending", "approved"):
            return {"ok": False, "error": "action is not pending"}
        a = self.store.get_action(aid)
        started = time.time()
        try:
            res = await self.upstream.call_tool(a["connector"], a["tool"], a["args"])
            status = "failed" if res["is_error"] else "executed"
        except Exception as e:  # noqa: BLE001
            res, status = {"is_error": True, "text": f"connector error: {e}"}, "failed"
        self.store.set_result(aid, status, res)
        self.store.audit("admin", a["connector"], a["tool"], WRITE, "allowed",
                         redact(a["args"]), status, int((time.time() - started) * 1000))
        if self.notifier:
            await self.notifier("outcome", {"id": aid, "summary": a["summary"], "status": status})
        return {"ok": True, "status": status, "result": res}

    async def deny(self, aid: str) -> dict[str, Any]:
        if not self.store.transition(aid, "pending", "denied"):
            return {"ok": False, "error": "action is not pending"}
        a = self.store.get_action(aid)
        self.store.audit("admin", a["connector"], a["tool"], WRITE, "blocked",
                         redact(a["args"]), "denied by user", 0)
        return {"ok": True, "status": "denied"}

    def expire(self) -> int:
        return self.store.expire(self.policy.pending_expiry_hours * 3600)


def as_text(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False)
