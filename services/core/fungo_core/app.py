"""FastAPI app: PWA API, first run wizard, internal hooks."""

from __future__ import annotations

import asyncio
import contextlib
import hmac
import json
import logging
import time
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import RedirectResponse, StreamingResponse
from pydantic import BaseModel

from . import accounts, auth, cloud, notify, resolve, spotify, telegram
from .agent import Agent
from .collectors import Collectors
from .config import cfg
from .db import DB
from .events import AnnounceChanges, Bus
from .gk import Gatekeeper
from .llm import Router
from .memory import Memory
from .proactive import Proactive
from .scheduler import Jobs
from .settings import Settings
from .vault import Vault

log = logging.getLogger("fungo")
# httpx logs every URL at INFO. URLs can hold secrets (the Telegram bot token), so keep it quiet.
for _name in ("httpx", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)


class Deps:
    def __init__(self, db: DB | None = None, gk: Gatekeeper | None = None):
        self.db = db or DB(str(cfg.db_path))
        self.settings = Settings(self.db)
        self.router = Router(self.db, self.settings)
        self.memory = Memory(self.db, self.router)
        self.gk = gk or Gatekeeper()
        self.vault = Vault(cfg.secrets_dir, cfg.secrets_key)
        self.spotify = spotify.SpotifyLogin()
        self.agent = Agent(self.db, self.settings, self.router, self.memory, self.gk)
        self.collectors = Collectors(self.db, self.gk)
        self.proactive = Proactive(self.db, self.settings, self.router, self.memory)
        self.bus = Bus()
        self.jobs = Jobs(self.db, self.settings, on_done=lambda name: self.bus.publish(f"job:{name}"))
        self.jobs.register("collect", self._collect)
        self.jobs.register("process", self.proactive.process)
        self.jobs.register("digest", self.proactive.digest)
        self.jobs.register("preferences", self.proactive.summarize_preferences)
        self.jobs.register("dream", self.memory.dream)
        self.jobs.register("reindex", self.memory.reindex)

    async def _collect(self) -> dict[str, int]:
        src = self.settings.all()["proactive"]["sources"]
        out = {}
        for name in ("mail", "calendar", "notes"):
            if src.get(name):
                try:
                    out[name] = await getattr(self.collectors, name)()
                except Exception as e:  # noqa: BLE001  one broken source must not block the others
                    log.warning("collector %s failed: %s", name, e)
                    out[name] = -1
        return out


class SetupBody(BaseModel):
    setup_token: str = ""
    password: str
    language: str = "it"
    profile_text: str = ""
    instructions_text: str = ""
    cloud: dict[str, Any] = {}
    proactive: dict[str, Any] = {}
    connector_modes: dict[str, str] = {}


class LoginBody(BaseModel):
    password: str


class ChatBody(BaseModel):
    message: str
    conversation_id: str | None = None
    images: list[str] = []
    force: str | None = None  # "local" | "cloud" | None


class FeedbackBody(BaseModel):
    feedback: str
    note: str = ""


class TextBody(BaseModel):
    text: str


def create_app(deps: Deps | None = None, run_background: bool = True) -> FastAPI:
    d = deps or Deps()

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI):
        tasks = []
        if run_background:
            d.jobs.start()
            tasks.append(asyncio.create_task(telegram.run(d.agent)))
        yield
        for t in tasks:
            t.cancel()
        if run_background:
            d.jobs.stop()

    app = FastAPI(title="Fungo core", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.deps = d

    app.add_middleware(AnnounceChanges, bus=d.bus)

    def ip(request: Request) -> str:
        return request.client.host if request.client else "?"

    def need_vault() -> None:
        if not d.vault.ready:
            raise HTTPException(503, "SECRETS_KEY is missing in .env: run make init, then make up.")

    def signed_in(request: Request) -> bool:
        return auth.valid_session(d.db, request.cookies.get(auth.COOKIE))

    def check_setup_token(request: Request, tok: str) -> None:
        auth.check_rate(ip(request))
        if cfg.setup_token and not hmac.compare_digest(tok, cfg.setup_token):
            auth.record_failure(ip(request))
            raise HTTPException(403, "Wrong setup token (see SETUP_TOKEN in .env)")

    def require(request: Request) -> None:
        if not signed_in(request):
            raise HTTPException(401, "Not signed in")

    def require_or_setup(request: Request) -> None:
        """Signed in, or still in the first run wizard with the right setup token."""
        if signed_in(request):
            return
        if d.settings.configured:
            raise HTTPException(401, "Not signed in")
        check_setup_token(request, request.headers.get("x-setup-token", ""))

    def require_internal(request: Request) -> None:
        tok = request.headers.get("authorization", "")
        if not cfg.internal_token or not hmac.compare_digest(tok, f"Bearer {cfg.internal_token}"):
            raise HTTPException(401, "unauthorized")

    # ---- health and wizard ------------------------------------------------------------
    async def probe(url: str) -> bool:
        try:
            async with httpx.AsyncClient(timeout=4) as c:
                return (await c.get(url)).status_code < 500
        except Exception:  # noqa: BLE001
            return False

    async def service_status() -> dict[str, Any]:
        names = {
            "sqush": f"{cfg.sqush_url}/health",
            "embeddings": f"{cfg.embeddings_url}/health",
            "whisper": f"{cfg.whisper_url}/health",
            "gatekeeper": f"{cfg.gatekeeper_url}/health",
            "ntfy": f"{cfg.ntfy_url}/v1/health",
        }
        res = await asyncio.gather(*[probe(u) for u in names.values()])
        out: dict[str, Any] = dict(zip(names, res, strict=True))
        mem = {}
        try:
            for line in open("/proc/meminfo"):
                k, v = line.split(":")
                if k in ("MemTotal", "MemAvailable"):
                    mem[k] = int(v.split()[0]) // 1024
        except OSError:
            pass
        return {"services": out, "ram_mb": mem, "cloud_available": d.router.cloud_available()}

    @app.get("/api/health/ping")  # the container healthcheck (services/core/Dockerfile)
    async def ping():
        return {"ok": True}

    @app.get("/api/setup/status")
    async def setup_status():
        return {"setup_done": d.settings.configured, "needs_setup_token": bool(cfg.setup_token),
                "cloud_models": cloud.SUGGESTED, "default_language": cfg.assistant_language}

    @app.get("/api/setup/checks")
    async def setup_checks():
        if d.settings.configured:
            raise HTTPException(403, "Setup is already done")
        status = await service_status()
        try:
            status["connectors"] = await d.gk.admin("GET", "/connectors")
        except Exception:  # noqa: BLE001
            status["connectors"] = []
        status["ntfy_topic"] = cfg.ntfy_topic
        return status

    @app.post("/api/setup/complete")
    async def setup_complete(body: SetupBody, request: Request, response: Response):
        if d.settings.configured:
            raise HTTPException(403, "Setup is already done")
        check_setup_token(request, body.setup_token)
        try:
            auth.set_password(d.db, body.password)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        patch: dict[str, Any] = {"language": body.language}
        if body.cloud:
            patch["cloud"] = {**body.cloud, "enabled": bool(body.cloud.get("api_key"))}
        if body.proactive:
            patch["proactive"] = body.proactive
        d.settings.update(patch)
        if body.profile_text.strip():
            d.memory.write("profile", "# Profile\n\n" + body.profile_text.strip() + "\n")
        if body.instructions_text.strip():
            d.memory.write("instructions", "# Instructions\n\n" + body.instructions_text.strip() + "\n")
        for name, mode in body.connector_modes.items():
            try:
                await d.gk.admin("PUT", f"/connectors/{name}/mode", json={"mode": mode})
            except Exception as e:  # noqa: BLE001
                log.warning("could not set mode for %s: %s", name, e)
        d.db.set_setting("setup_done", True)
        d.jobs.schedule()
        response.set_cookie(value=auth.new_session(d.db), **auth.cookie_args())
        asyncio.create_task(d.memory.reindex())
        return {"ok": True}

    # ---- auth -----------------------------------------------------------------------
    @app.post("/api/login")
    async def login(body: LoginBody, request: Request, response: Response):
        auth.check_rate(ip(request))
        if not auth.verify_password(d.db, body.password):
            auth.record_failure(ip(request))
            raise HTTPException(401, "Wrong password")
        response.set_cookie(value=auth.new_session(d.db), **auth.cookie_args())
        return {"ok": True}

    @app.post("/api/logout")
    async def logout(request: Request, response: Response):
        tok = request.cookies.get(auth.COOKIE)
        if tok:
            auth.end_session(d.db, tok)
        response.delete_cookie(auth.COOKIE, path="/")
        return {"ok": True}

    @app.get("/api/me")
    async def me(request: Request):
        return {"signed_in": signed_in(request),
                "setup_done": d.settings.configured}

    # ---- health (authenticated) ---------------------------------------------------------
    @app.get("/api/health", dependencies=[Depends(require)])
    async def health():
        return await service_status()

    @app.get("/api/ntfy-info", dependencies=[Depends(require)])
    async def ntfy_info():
        """What the user types into the ntfy phone app."""
        return {"server": cfg.ntfy_public_url, "topic": cfg.ntfy_topic, "user": cfg.ntfy_user,
                "password": cfg.ntfy_password}

    @app.get("/api/events", dependencies=[Depends(require)])
    async def events():
        return StreamingResponse(d.bus.stream(), media_type="text/event-stream",
                                 headers={"cache-control": "no-cache", "x-accel-buffering": "no"})

    # ---- chat ---------------------------------------------------------------------------
    @app.post("/api/chat", dependencies=[Depends(require)])
    async def chat(body: ChatBody):
        if body.force not in (None, "local", "cloud"):
            raise HTTPException(400, "force must be local or cloud")

        async def gen():
            async for ev in d.agent.chat(body.message, body.conversation_id, body.images or None, body.force):
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
            d.bus.publish("chat")  # a new conversation, maybe a new memory, for the other screens

        return StreamingResponse(gen(), media_type="text/event-stream",
                                 headers={"cache-control": "no-cache", "x-accel-buffering": "no"})

    @app.get("/api/conversations", dependencies=[Depends(require)])
    async def conversations():
        return d.db.q("SELECT * FROM conversations ORDER BY updated_at DESC LIMIT 100")

    @app.get("/api/conversations/{cid}", dependencies=[Depends(require)])
    async def conversation(cid: str):
        msgs = d.db.q("SELECT role, content, meta_json, created_at FROM messages "
                      "WHERE conversation_id=? ORDER BY id", (cid,))
        for m in msgs:
            m["meta"] = json.loads(m.pop("meta_json") or "{}")
        return {"id": cid, "messages": msgs}

    @app.delete("/api/conversations/{cid}", dependencies=[Depends(require)])
    async def delete_conversation(cid: str):
        d.db.x("DELETE FROM messages WHERE conversation_id=?", (cid,))
        d.db.x("DELETE FROM conversations WHERE id=?", (cid,))
        return {"ok": True}

    @app.post("/api/transcribe", dependencies=[Depends(require)])
    async def transcribe(file: UploadFile = File(...)):
        data = await file.read()
        if len(data) > 25_000_000:
            raise HTTPException(413, "Audio too large")
        try:
            async with httpx.AsyncClient(timeout=300) as c:
                r = await c.post(f"{cfg.whisper_url}/v1/audio/transcriptions",
                                 files={"file": (file.filename or "audio.webm", data,
                                                 file.content_type or "audio/webm")},
                                 data={"language": d.settings.all()["language"]})
                r.raise_for_status()
        except Exception as e:  # noqa: BLE001
            raise HTTPException(502, f"Speech to text unavailable: {e}") from e
        return {"text": r.json().get("text", "").strip()}

    # ---- cards ---------------------------------------------------------------------------
    @app.get("/api/cards", dependencies=[Depends(require)])
    async def cards(status: str = "active"):
        where = "status NOT IN ('dismissed', 'done')" if status == "active" else "1=1"
        rows = d.db.q(f"SELECT * FROM cards WHERE {where} ORDER BY priority DESC, id DESC LIMIT 100")
        for r in rows:
            r["suggested_prompts"] = json.loads(r.pop("suggested_prompts_json") or "[]")
            r["source_event_ids"] = json.loads(r.pop("source_event_ids_json") or "[]")
            extra = json.loads(r.pop("extra_json", None) or "{}")
            r["people"], r["facts"] = extra.get("people", []), extra.get("facts", [])
            ids = [i for i in r["source_event_ids"] if isinstance(i, int)][:20]
            r["sources"] = sorted({e["source"] for e in d.db.q(
                f"SELECT source FROM events WHERE id IN ({','.join('?' * len(ids))})", ids)}) if ids else []
        return rows

    @app.post("/api/cards/{cid}/feedback", dependencies=[Depends(require)])
    async def card_feedback(cid: int, body: FeedbackBody):
        try:
            d.proactive.add_feedback(cid, body.feedback, body.note)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return {"ok": True}

    @app.post("/api/cards/{cid}/dismiss", dependencies=[Depends(require)])
    async def card_dismiss(cid: int):
        d.db.x("UPDATE cards SET status='dismissed' WHERE id=?", (cid,))
        return {"ok": True}

    @app.post("/api/cards/{cid}/seen", dependencies=[Depends(require)])
    async def card_seen(cid: int):
        d.db.x("UPDATE cards SET status='seen' WHERE id=? AND status='new'", (cid,))
        return {"ok": True}

    @app.post("/api/cards/{cid}/ask", dependencies=[Depends(require)])
    async def card_ask(cid: int):
        """Open a conversation seeded with the card, ready for the user's follow up."""
        card = d.db.one("SELECT * FROM cards WHERE id=?", (cid,))
        if not card:
            raise HTTPException(404, "No such card")
        conv = f"card{cid}-{int(time.time())}"
        now = time.time()
        d.db.x("INSERT INTO conversations VALUES(?,?,?,?,?)", (conv, notify.plain(card["title"])[:60], now, now, "pwa"))
        d.db.x("INSERT INTO messages(conversation_id,role,content,meta_json,created_at) VALUES(?,?,?,?,?)",
               (conv, "assistant", f"{card['title']}\n\n{card['body']}\n\nWhy: {card['why']}",
                json.dumps({"card_id": cid}), now))
        return {"conversation_id": conv}

    # ---- memory --------------------------------------------------------------------------
    @app.get("/api/memory/{key}", dependencies=[Depends(require)])
    async def memory_get(key: str):
        if key not in ("profile", "instructions", "memory", "dreams"):
            raise HTTPException(404, "unknown memory file")
        return {"text": d.memory.read(key)}

    @app.put("/api/memory/{key}", dependencies=[Depends(require)])
    async def memory_put(key: str, body: TextBody):
        if key not in ("profile", "instructions", "memory"):
            raise HTTPException(404, "this file cannot be edited")
        d.memory.write(key, body.text)
        asyncio.create_task(d.memory.reindex())
        return {"ok": True}

    @app.get("/api/memory-search", dependencies=[Depends(require)])
    async def memory_search(q: str):
        return await d.memory.search(q, 8)

    @app.post("/api/memory/dream", dependencies=[Depends(require)])
    async def dream_now():
        return await d.memory.dream()

    # ---- actions (confirmations), audit, connectors ---------------------------------------
    @app.get("/api/actions", dependencies=[Depends(require)])
    async def actions(status: str | None = None):
        return await d.gk.admin("GET", "/actions", params={"status": status} if status else None)

    @app.get("/api/actions/{aid}", dependencies=[Depends(require)])
    async def action(aid: str):
        try:
            return await d.gk.admin("GET", f"/actions/{aid}")
        except httpx.HTTPStatusError as e:
            raise HTTPException(e.response.status_code, "Unknown action") from e

    async def approve_action(aid: str) -> Any:
        res = await d.gk.admin("POST", f"/actions/{aid}/approve")
        if isinstance(res, dict) and res.get("status") == "executed":
            a = await d.gk.admin("GET", f"/actions/{aid}")
            res["resolved_cards"] = resolve.after_action(d.db, a["connector"], a["tool"], a["args"])
        return res

    @app.post("/api/actions/{aid}/approve", dependencies=[Depends(require)])
    async def approve(aid: str):
        return await approve_action(aid)

    @app.post("/api/actions/{aid}/deny", dependencies=[Depends(require)])
    async def deny(aid: str):
        return await d.gk.admin("POST", f"/actions/{aid}/deny")

    @app.get("/api/audit", dependencies=[Depends(require)])
    async def audit():
        return await d.gk.admin("GET", "/audit")

    @app.get("/api/connectors", dependencies=[Depends(require)])
    async def connectors():
        return await d.gk.admin("GET", "/connectors")

    @app.put("/api/connectors/{name}/mode", dependencies=[Depends(require)])
    async def connector_mode(name: str, body: dict[str, str]):
        return await d.gk.admin("PUT", f"/connectors/{name}/mode", json=body)

    # ---- cloud model (OpenRouter) ----------------------------------------------------------
    @app.post("/api/cloud/check", dependencies=[Depends(require_or_setup)])
    async def cloud_check(body: dict[str, Any], request: Request):
        auth.check_rate(ip(request))
        key = str(body.get("api_key") or "")
        if key in ("", "********"):
            key = d.settings.all()["cloud"].get("api_key") or ""
        return await cloud.check(key, str(body.get("model") or ""))

    @app.get("/api/cloud/models", dependencies=[Depends(require_or_setup)])
    async def cloud_models():
        return cloud.SUGGESTED

    # ---- accounts (mail, calendar) ----------------------------------------------------------
    @app.get("/api/accounts", dependencies=[Depends(require_or_setup)])
    async def list_accounts():
        out: dict[str, Any] = {"demo": cfg.demo_accounts, "vault_ready": d.vault.ready,
                               "presets": accounts.PRESETS}
        for name in ("mail", "calendar", "spotify"):
            try:
                acct = d.vault.get(name)
                out[name] = spotify.public(acct) if name == "spotify" else accounts.public(name, acct)
            except Exception:  # noqa: BLE001  unreadable (key changed): ask to connect again
                out[name] = {"connected": False, "broken": True}
        out["spotify"]["redirect_uri"] = spotify.redirect_uri(cfg.public_url) if cfg.public_url else ""
        return out

    # Spotify: OAuth with the user's own app (ADR 0012). Signed in only, not in the wizard.
    @app.post("/api/accounts/spotify/start", dependencies=[Depends(require)])
    async def spotify_start(body: dict[str, Any]):
        need_vault()
        try:
            return {"url": d.spotify.start(str(body.get("client_id") or ""))}
        except spotify.SpotifyError as e:
            raise HTTPException(400, str(e)) from e

    # Spotify sends the browser back here. The session cookie is SameSite=Strict, so it is not
    # sent on this cross-site redirect: the single-use state from /start is what authorizes it.
    @app.get("/api/accounts/spotify/callback")
    async def spotify_callback(state: str = "", code: str = "", error: str = ""):
        try:
            await d.spotify.finish(d.vault, d.gk, code, state, error)
            target = "/#/apps?spotify=connected"
        except spotify.SpotifyError as e:
            log.info("spotify login failed: %s", e)
            target = "/#/apps?" + urlencode({"spotify_error": str(e)})
        except Exception:  # noqa: BLE001  network or an unexpected answer from Spotify
            log.exception("spotify login failed")
            target = "/#/apps?" + urlencode({"spotify_error": "Fungo could not finish the login with Spotify. Try again."})
        return RedirectResponse(target, status_code=303)

    @app.put("/api/accounts/{name}", dependencies=[Depends(require_or_setup)])
    async def connect_account(name: str, body: dict[str, Any], request: Request):
        if name not in ("mail", "calendar"):
            raise HTTPException(404, "Unknown account")
        need_vault()
        auth.check_rate(ip(request))
        try:
            return await accounts.connect(d.vault, d.gk, name, body)
        except accounts.AccountError as e:
            raise HTTPException(400, str(e)) from e

    # Home player: read through the background (read only) door, controls through the interactive
    # one, so the connector's permission (Free, Ask first, Read only) applies to the buttons too.
    @app.get("/api/spotify/now", dependencies=[Depends(require)])
    async def spotify_now():
        try:
            connected = bool(d.vault.get("spotify"))
        except Exception:  # noqa: BLE001  unreadable vault counts as not connected
            connected = False
        if not connected:
            return {"connected": False}
        res = await d.gk.call("background", "spotify__now_playing", {})
        if res.get("status") != "ok":
            return {"connected": True, "active": False, "error": accounts.tool_error(res)[:200]}
        return spotify.for_home(res.get("data") or {})

    @app.get("/api/spotify/art", dependencies=[Depends(require)])
    async def spotify_art(u: str):
        try:
            body, ctype = await spotify.art(u)
        except (spotify.SpotifyError, httpx.HTTPError) as e:
            raise HTTPException(404, "No cover") from e
        return Response(body, media_type=ctype, headers={"cache-control": "private, max-age=86400"})

    @app.post("/api/spotify/{action}", dependencies=[Depends(require)])
    async def spotify_control(action: str):
        if action not in spotify.CONTROLS:
            raise HTTPException(404, "Unknown control")
        res = await d.gk.call("interactive", f"spotify__{action}", {})
        if res.get("status") == "error":
            raise HTTPException(400, accounts.tool_error(res)[:200])
        return {"status": res.get("status"), "message": res.get("message", "")}

    @app.delete("/api/accounts/{name}", dependencies=[Depends(require)])
    async def disconnect_account(name: str):
        if name not in ("mail", "calendar", "spotify"):
            raise HTTPException(404, "Unknown account")
        d.vault.delete(name)
        return {"connected": False}

    # ---- settings, jobs -----------------------------------------------------------------------
    @app.get("/api/settings", dependencies=[Depends(require)])
    async def get_settings():
        return d.settings.public()

    @app.put("/api/settings", dependencies=[Depends(require)])
    async def put_settings(patch: dict[str, Any]):
        if patch.get("language") not in ("it", "en"):
            patch.pop("language", None)
        out = d.settings.update(patch)
        d.jobs.schedule()
        return out

    @app.get("/api/jobs", dependencies=[Depends(require)])
    async def jobs():
        return d.db.q("SELECT * FROM job_runs ORDER BY id DESC LIMIT 60")

    @app.post("/api/jobs/{name}/run", dependencies=[Depends(require)])
    async def run_job(name: str):
        if name not in d.jobs.funcs:
            raise HTTPException(404, "unknown job")
        return {"result": await d.jobs.run(name)}

    @app.get("/api/llm-log", dependencies=[Depends(require)])
    async def llm_log():
        return d.db.q("SELECT ts, logical, target, ok, ms, purpose FROM llm_log ORDER BY id DESC LIMIT 100")

    # ---- internal hooks and notification actions -------------------------------------------------
    @app.post("/internal/gatekeeper-event", dependencies=[Depends(require_internal)])
    async def gatekeeper_event(ev: dict[str, Any]):
        d.bus.publish("actions")
        if ev.get("kind") == "pending":
            await notify.notify_pending_action(ev["id"], ev["summary"])
        elif ev.get("kind") == "outcome":
            await notify.notify_outcome(ev["summary"], ev["status"])
        return {"ok": True}

    @app.post("/api/ntfy/{kind}/{ident}")
    async def ntfy_action(kind: str, ident: str, request: Request):
        token = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
        if kind not in ("approve", "deny", "useful", "not-useful") or not notify.verify_action_token(
                kind, ident, token):
            raise HTTPException(401, "unauthorized")
        if kind == "approve":
            await approve_action(ident)
        elif kind == "deny":
            await d.gk.admin("POST", f"/actions/{ident}/deny")
        else:
            d.proactive.add_feedback(int(ident), "useful" if kind == "useful" else "not_useful")
        return {"ok": True}

    return app


def main() -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO)
    logging.getLogger("uvicorn.access").addFilter(_HideOAuthCode())
    # Open event streams never end on their own: do not wait for them on shutdown.
    uvicorn.run(create_app(), host="0.0.0.0", port=8200, log_level="info", timeout_graceful_shutdown=3)


class _HideOAuthCode(logging.Filter):
    """The access log would print the one time code Spotify sends to the callback."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) >= 3 and "/callback?" in str(record.args[2]):
            record.args = (*record.args[:2], str(record.args[2]).split("?")[0] + "?…", *record.args[3:])
        return True


if __name__ == "__main__":
    main()
