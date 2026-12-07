"""Redaction of tool arguments before they are written to the audit log."""

from __future__ import annotations

from typing import Any

SECRET_HINTS = ("password", "passwd", "token", "secret", "api_key", "apikey", "authorization")
LONG_TEXT_LIMIT = 200


def redact(value: Any, key: str = "") -> Any:
    if any(h in key.lower() for h in SECRET_HINTS):
        return "[removed]"
    if isinstance(value, dict):
        return {k: redact(v, str(k)) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v, key) for v in value]
    if isinstance(value, str) and len(value) > LONG_TEXT_LIMIT:
        return value[:LONG_TEXT_LIMIT] + f"... [{len(value) - LONG_TEXT_LIMIT} more chars]"
    return value
