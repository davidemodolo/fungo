"""Deterministic, human readable summaries of write calls. Never produced by a model."""

from __future__ import annotations

from typing import Any

from .redact import redact

DEFAULT_TEMPLATES = {
    "send_message": "Send an email to {to} with subject '{subject}'",
    "create_event": "Create the calendar event '{title}' starting at {start}",
    "write_note": "Write the note '{path}'",
}


class _Safe(dict):
    def __missing__(self, key: str) -> str:
        return "?"


def summarize(connector: str, tool: str, args: dict[str, Any], template: str | None = None) -> str:
    template = template or DEFAULT_TEMPLATES.get(tool)
    safe = {k: (str(v)[:120] if v is not None else "?") for k, v in args.items()}
    if template:
        try:
            return f"[{connector}] " + template.format_map(_Safe(safe))
        except (ValueError, IndexError):
            pass
    shown = ", ".join(f"{k}={v!r}" for k, v in list(redact(args).items())[:4])
    return f"[{connector}] Run {tool}({shown})"
