"""A scripted OpenAI compatible server (chat + embeddings) for tests that must not need a GPU."""

from __future__ import annotations

import hashlib
import json
import socket
import threading
import time
from collections.abc import Callable
from typing import Any

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class FakeLLM:
    """`script` is a callable(request_json) -> {"content": str, "tool_calls": [...]}."""

    def __init__(self, script: Callable[[dict], dict] | None = None):
        self.script = script or (lambda req: {"content": "ok"})
        self.requests: list[dict] = []
        self.busy = 0
        self.fail = False
        self.fail_status = 503
        self.port = _free_port()
        self.app = self._build()
        self.server = uvicorn.Server(uvicorn.Config(self.app, host="127.0.0.1", port=self.port,
                                                    log_level="error"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> FakeLLM:
        self.thread.start()
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.1).close()
                return self
            except OSError:
                time.sleep(0.05)
        raise RuntimeError("fake llm did not start")

    def stop(self) -> None:
        self.server.should_exit = True
        self.thread.join(timeout=5)

    def _build(self) -> FastAPI:
        app = FastAPI()

        @app.get("/health")
        async def health():
            return {"status": "ok"}

        @app.get("/v1/models")
        async def models():
            return {"data": [{"id": "qwen4-35b-a3b-vision"}]}

        @app.get("/metrics")
        async def metrics():
            return StreamingResponse(iter([f"llamacpp:requests_processing {self.busy}\n"]),
                                     media_type="text/plain")

        @app.post("/v1/embeddings")
        async def embeddings(req: Request):
            body = await req.json()
            inputs = body["input"] if isinstance(body["input"], list) else [body["input"]]
            data = []
            for i, text in enumerate(inputs):
                # Bag of words hashed into 64 dims: similar texts get similar vectors.
                v = [0.0] * 64
                for w in "".join(c if c.isalnum() else " " for c in text.lower()).split():
                    v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 64] += 1.0
                data.append({"index": i, "embedding": v})
            return {"data": data}

        @app.post("/v1/chat/completions")
        async def chat(req: Request):
            body = await req.json()
            self.requests.append(body)
            if self.fail:
                return JSONResponse({"error": "down"}, status_code=self.fail_status)
            out = self.script(body)
            content, calls = out.get("content", ""), out.get("tool_calls") or []
            if not body.get("stream"):
                msg: dict[str, Any] = {"role": "assistant", "content": content}
                if calls:
                    msg["tool_calls"] = [{"id": f"c{i}", "type": "function", "function": {
                        "name": c["name"], "arguments": json.dumps(c.get("args", {}))}}
                        for i, c in enumerate(calls)]
                return {"choices": [{"message": msg}]}

            def gen():
                if content:
                    for i in range(0, len(content), 8):
                        yield "data: " + json.dumps({"choices": [{"delta": {"content": content[i:i + 8]}}]}) + "\n\n"
                for i, c in enumerate(calls):
                    yield "data: " + json.dumps({"choices": [{"delta": {"tool_calls": [{
                        "index": i, "id": f"c{i}", "function": {
                            "name": c["name"], "arguments": json.dumps(c.get("args", {}))}}]}}]}) + "\n\n"
                yield "data: [DONE]\n\n"

            return StreamingResponse(gen(), media_type="text/event-stream")

        return app
