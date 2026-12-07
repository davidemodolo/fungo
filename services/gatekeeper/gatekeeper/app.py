"""HTTP app: two MCP endpoints with separate tokens, plus an admin REST API for core."""

from __future__ import annotations

import asyncio
import contextlib
import hmac
import os
from typing import Any

import httpx
import mcp.types as types
import uvicorn
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route
from starlette.types import ASGIApp, Receive, Scope, Send

from .engine import BACKGROUND, INTERACTIVE, Engine, as_text
from .policy import load_policy
from .store import Store
from .upstream import McpUpstream


def build_mcp_server(engine: Engine, endpoint: str) -> Server:
    server: Server = Server(f"fungo-gatekeeper-{endpoint}")

    @server.list_tools()
    async def _list() -> list[types.Tool]:
        return [types.Tool(name=t.name, description=t.description, inputSchema=t.input_schema)
                for t in await engine.list_tools(endpoint)]

    @server.call_tool()
    async def _call(name: str, arguments: dict[str, Any]):
        res = await engine.call_tool(endpoint, name, arguments or {})
        return [types.TextContent(type="text", text=as_text(res))]

    return server


class BearerAuth:
    """Rejects any request without the right bearer token (constant time comparison)."""

    def __init__(self, app: ASGIApp, token: str):
        self.app, self.token = app, token

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] == "http":
            auth = dict(scope["headers"]).get(b"authorization", b"").decode()
            expected = f"Bearer {self.token}"
            if not self.token or not hmac.compare_digest(auth, expected):
                await JSONResponse({"error": "unauthorized"}, status_code=401)(scope, receive, send)
                return
        await self.app(scope, receive, send)


def make_app(engine: Engine, tokens: dict[str, str], admin_token: str) -> Starlette:
    managers = {}
    mounts = []
    for endpoint in (INTERACTIVE, BACKGROUND):
        mgr = StreamableHTTPSessionManager(build_mcp_server(engine, endpoint), json_response=True,
                                           stateless=True)
        managers[endpoint] = mgr
        mounts.append(Mount(f"/mcp/{endpoint}", app=BearerAuth(mgr.handle_request, tokens[endpoint])))

    async def connectors(_: Request):
        out = []
        for name, cp in engine.policy.connectors.items():
            try:
                tools = await engine.upstream.list_tools(name)
                reachable = True
            except Exception:
                tools, reachable = [], False
            out.append({"name": name, "account": cp.account, "mode": engine.mode(name),
                        "reachable": reachable,
                        "tools": [{"name": t.name, "class": cp.classify(t.name)} for t in tools]})
        return JSONResponse(out)

    async def set_mode(request: Request):
        body = await request.json()
        name, mode = request.path_params["name"], body.get("mode")
        if name not in engine.policy.connectors or mode not in ("read_only", "review", "read_write"):
            return JSONResponse({"error": "bad request"}, status_code=400)
        engine.store.set_mode(name, mode)
        return JSONResponse({"ok": True})

    async def actions(request: Request):
        return JSONResponse(engine.store.list_actions(request.query_params.get("status")))

    async def action(request: Request):
        a = engine.store.get_action(request.path_params["id"])
        return JSONResponse(a) if a else JSONResponse({"error": "not found"}, status_code=404)

    async def approve(request: Request):
        return JSONResponse(await engine.approve(request.path_params["id"]))

    async def deny(request: Request):
        return JSONResponse(await engine.deny(request.path_params["id"]))

    async def audit(_: Request):
        return JSONResponse(engine.store.list_audit())

    async def health(_: Request):
        return JSONResponse({"ok": True})

    admin_routes = [
        Route("/connectors", connectors),
        Route("/connectors/{name}/mode", set_mode, methods=["PUT"]),
        Route("/actions", actions),
        Route("/actions/{id}", action),
        Route("/actions/{id}/approve", approve, methods=["POST"]),
        Route("/actions/{id}/deny", deny, methods=["POST"]),
        Route("/audit", audit),
    ]

    @contextlib.asynccontextmanager
    async def lifespan(_: Starlette):
        async def expiry_loop():
            while True:
                await asyncio.sleep(600)
                engine.expire()

        task = asyncio.create_task(expiry_loop())
        try:
            async with contextlib.AsyncExitStack() as stack:
                for m in managers.values():
                    await stack.enter_async_context(m.run())
                yield
        finally:
            task.cancel()

    return Starlette(
        routes=[Route("/health", health), *mounts,
                Mount("/admin", app=BearerAuth(Starlette(routes=admin_routes), admin_token))],
        lifespan=lifespan,
    )


def main() -> None:
    policy = load_policy(os.environ.get("POLICY_FILE", "/config/policy.yaml"))
    store = Store(os.environ.get("DB_PATH", "/data/gatekeeper.sqlite"))
    upstream = McpUpstream(
        {n: c.url for n, c in policy.connectors.items()},
        {n: c.headers for n, c in policy.connectors.items() if c.headers},
    )
    core_url = os.environ.get("CORE_URL", "http://core:8200")
    core_token = os.environ.get("INTERNAL_TOKEN", "")

    async def notify(kind: str, payload: dict[str, Any]) -> None:
        try:
            async with httpx.AsyncClient(timeout=5) as c:
                await c.post(f"{core_url}/internal/gatekeeper-event",
                             json={"kind": kind, **payload},
                             headers={"authorization": f"Bearer {core_token}"})
        except Exception:
            pass  # notification is best effort: the action stays visible in the PWA

    engine = Engine(policy, store, upstream, notify)
    app = make_app(
        engine,
        {INTERACTIVE: os.environ["GATEKEEPER_TOKEN_INTERACTIVE"],
         BACKGROUND: os.environ["GATEKEEPER_TOKEN_BACKGROUND"]},
        os.environ["GATEKEEPER_TOKEN_ADMIN"],
    )
    uvicorn.run(app, host="0.0.0.0", port=8100, log_level="info")


if __name__ == "__main__":
    main()
