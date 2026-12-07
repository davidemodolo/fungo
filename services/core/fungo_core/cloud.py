"""Check an OpenRouter key and model before saving them, so a typo shows up at once and not at the
first chat that needs the cloud."""

from __future__ import annotations

from typing import Any

import httpx

from .config import cfg

SUGGESTED = [
    ("anthropic/claude-haiku-5.5", "Claude Haiku 5.5, cheap and good (default)"),
    ("deepseek/deepseek-v4.1-flash", "DeepSeek V4.1 Flash, the cheapest good one"),
    ("qwen/qwen4-35b-a3b", "Qwen4 35B A3B, the same model as the local one"),
    ("google/gemini-3.8-flash", "Gemini 3.8 Flash, fast"),
    ("anthropic/claude-sonnet-5.5", "Claude Sonnet 5.5, stronger, about 20 times the price"),
]


async def check(api_key: str, model: str) -> dict[str, Any]:
    """Return {"ok": True, ...} or {"ok": False, "error": text for the user}."""
    if not api_key:
        return {"ok": False, "error": "Paste your OpenRouter API key."}
    if not model:
        return {"ok": False, "error": "Choose a model."}
    base = cfg.cloud_base_url
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            k = await c.get(f"{base}/key", headers={"authorization": f"Bearer {api_key}"})
            if k.status_code in (401, 403):
                return {"ok": False, "error": "OpenRouter refused this key. Copy it again from openrouter.ai/keys."}
            k.raise_for_status()
            models = (await c.get(f"{base}/models")).json().get("data", [])
    except httpx.HTTPError as e:
        return {"ok": False, "error": f"OpenRouter is not reachable: {e}"}
    found = next((m for m in models if m.get("id") == model), None)
    if not found:
        return {"ok": False, "error": f"OpenRouter has no model called {model}."}
    if "tools" not in (found.get("supported_parameters") or []):
        return {"ok": False, "error": f"{model} cannot use tools, so it could not read your mail or calendar. Choose another model."}
    info = k.json().get("data", {})
    if info.get("limit_remaining") is not None and info["limit_remaining"] <= 0:
        return {"ok": False, "error": "This key has no credit left. Raise its limit at openrouter.ai/keys."}
    return {"ok": True, "model": model, "remaining": info.get("limit_remaining"),
            "vision": "image" in (found.get("architecture", {}).get("input_modalities") or [])}
