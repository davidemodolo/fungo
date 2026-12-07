"""Model router with logical names (replaces a LiteLLM proxy, see ADR 0002).

  local       Sqush, always
  cloud       the external provider, only when configured and enabled
  chat        local; falls back to cloud on error or timeout when fallback is on
  background  local only, never falls back (private data stays on the machine)
  embed       the CPU embeddings server

Every call is logged (logical name, real target, no content) so the UI can show where an
answer came from."""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from typing import Any

import httpx

from .config import cfg
from .db import DB
from .settings import Settings


class LLMUnavailable(Exception):
    pass


CLOUD_MAX_TOKENS = 4096
_CLOUD_STATUS = {
    401: "OpenRouter refused the API key. Paste it again in Settings.",
    402: "OpenRouter says there is not enough credit for this request. Add credit at "
         "openrouter.ai/settings/credits or raise the key's limit at openrouter.ai/keys.",
    429: "OpenRouter is rate limiting this key. Try again in a minute.",
}


def _explain(target: str, e: Exception) -> Exception:
    """Turn cloud HTTP errors into a sentence the user can act on."""
    if target == "cloud" and isinstance(e, httpx.HTTPStatusError):
        text = _CLOUD_STATUS.get(e.response.status_code)
        if text:
            return LLMUnavailable(text)
    return e


class Router:
    def __init__(self, db: DB, settings: Settings, local_timeout: float = 600.0):
        self.db, self.settings, self.local_timeout = db, settings, local_timeout

    # targets -----------------------------------------------------------------
    def _local(self) -> tuple[str, dict[str, str], str]:
        return f"{cfg.sqush_url}/v1", {}, cfg.local_model

    def _cloud(self) -> tuple[str, dict[str, str], str] | None:
        c = self.settings.all()["cloud"]
        base = self.settings.cloud_base_url()
        if not (c["enabled"] and c.get("api_key") and c.get("model") and base):
            return None
        return base, {"authorization": f"Bearer {c['api_key']}", "x-title": "Fungo"}, c["model"]

    def cloud_available(self) -> bool:
        return self._cloud() is not None

    def plan(self, logical: str, force: str | None = None) -> list[str]:
        """Ordered list of targets to try."""
        if logical == "local" or logical == "background":
            return ["local"]
        if logical == "cloud":
            return ["cloud"]
        if force == "cloud":
            return ["cloud"]
        if force == "local":
            return ["local"]
        fb = self.settings.all()["cloud"]["fallback"]
        return ["local", "cloud"] if fb and self.cloud_available() else ["local"]

    @staticmethod
    def _body(target: str, model: str, messages: list[dict], params: dict) -> dict:
        body = {"model": model, "messages": messages, **params}
        if target == "cloud":
            # Without a limit OpenRouter reserves the model's whole output window against the credit
            # and answers 402 on a small balance.
            body.setdefault("max_tokens", CLOUD_MAX_TOKENS)
        return body

    def _log(self, logical, target, ok, started, purpose=""):
        self.db.x("INSERT INTO llm_log(ts,logical,target,ok,ms,purpose) VALUES(?,?,?,?,?,?)",
                  (time.time(), logical, target, int(ok), int((time.time() - started) * 1000), purpose))

    # chat --------------------------------------------------------------------
    async def complete(self, logical: str, messages: list[dict], *, purpose: str = "",
                       force: str | None = None, **params: Any) -> tuple[dict, str]:
        """Non streaming completion. Returns (response json, target used)."""
        last: Exception | None = None
        for target in self.plan(logical, force):
            conf = self._local() if target == "local" else self._cloud()
            if conf is None:
                last = LLMUnavailable("cloud is not configured")
                continue
            base, headers, model = conf
            started = time.time()
            try:
                async with httpx.AsyncClient(timeout=self.local_timeout if target == "local" else 120) as c:
                    r = await c.post(f"{base}/chat/completions", headers=headers,
                                     json=self._body(target, model, messages, params))
                    r.raise_for_status()
                self._log(logical, target, True, started, purpose)
                return r.json(), target
            except Exception as e:  # noqa: BLE001
                self._log(logical, target, False, started, purpose)
                last = _explain(target, e)
        raise LLMUnavailable(str(last) if last else "no target")

    async def stream(self, logical: str, messages: list[dict], *, purpose: str = "",
                     force: str | None = None, **params: Any) -> AsyncIterator[dict]:
        """Streaming completion. Yields OpenAI style chunk dicts, then {"_target": name}.
        Falls back only before the first chunk was produced."""
        last: Exception | None = None
        for target in self.plan(logical, force):
            conf = self._local() if target == "local" else self._cloud()
            if conf is None:
                last = LLMUnavailable("cloud is not configured")
                continue
            base, headers, model = conf
            started, produced = time.time(), False
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(self.local_timeout, connect=10)) as c:
                    async with c.stream("POST", f"{base}/chat/completions", headers=headers,
                                        json=self._body(target, model, messages,
                                                        {"stream": True, **params})) as r:
                        r.raise_for_status()
                        async for line in r.aiter_lines():
                            if not line.startswith("data:"):
                                continue
                            data = line[5:].strip()
                            if data == "[DONE]":
                                break
                            produced = True
                            yield json.loads(data)
                self._log(logical, target, True, started, purpose)
                yield {"_target": target}
                return
            except Exception as e:  # noqa: BLE001
                self._log(logical, target, False, started, purpose)
                last = _explain(target, e)
                if produced:
                    raise LLMUnavailable(f"stream interrupted: {e}") from e
        raise LLMUnavailable(str(last) if last else "no target")

    # embeddings --------------------------------------------------------------
    async def embed(self, texts: list[str]) -> list[list[float]]:
        started = time.time()
        try:
            async with httpx.AsyncClient(timeout=120) as c:
                r = await c.post(f"{cfg.embeddings_url}/v1/embeddings",
                                 json={"model": cfg.embed_model, "input": texts})
                r.raise_for_status()
            self._log("embed", "embeddings", True, started)
            return [d["embedding"] for d in sorted(r.json()["data"], key=lambda d: d["index"])]
        except Exception as e:  # noqa: BLE001
            self._log("embed", "embeddings", False, started)
            raise LLMUnavailable(f"embeddings unavailable: {e}") from e

    # local server load -------------------------------------------------------
    async def local_busy(self) -> bool:
        """True when Sqush is already processing a request (it has a single slot)."""
        try:
            async with httpx.AsyncClient(timeout=5) as c:
                r = await c.get(f"{cfg.sqush_url}/metrics")
            for line in r.text.splitlines():
                if line.startswith("llamacpp:requests_processing"):
                    return float(line.split()[-1]) > 0
        except Exception:  # noqa: BLE001
            return False  # unknown: the request itself will fail cleanly if Sqush is down
        return False

    async def local_up(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5) as c:
                return (await c.get(f"{cfg.sqush_url}/v1/models")).status_code == 200
        except Exception:  # noqa: BLE001
            return False
