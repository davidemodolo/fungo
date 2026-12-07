"""policy.yaml loading. Only this file decides what a tool is: MCP annotations are ignored."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

MODES = ("read_only", "review", "read_write")
READ, WRITE = "read", "write"


@dataclass
class ConnectorPolicy:
    name: str
    url: str
    mode: str = "review"
    account: str = ""
    tools: dict[str, str] = field(default_factory=dict)
    summaries: dict[str, str] = field(default_factory=dict)
    default_unknown: str = WRITE
    headers: dict[str, str] = field(default_factory=dict)
    # Own hourly write budget, kept apart from the shared one (for harmless, frequent writes such
    # as skipping a song). None: the connector counts against limits.write_per_hour.
    write_per_hour: int | None = None

    def classify(self, tool: str) -> str:
        cls = self.tools.get(tool)
        # Anything unlisted, or listed with an unrecognized class, counts as write.
        # (default_unknown can only ever be 'write': a tool is never read by default.)
        if cls == READ:
            return READ
        if cls == WRITE:
            return WRITE
        return WRITE


@dataclass
class Policy:
    connectors: dict[str, ConnectorPolicy]
    write_per_hour: int = 20
    pending_expiry_hours: int = 24


def load_policy(path: str | Path) -> Policy:
    raw = yaml.safe_load(Path(path).read_text()) or {}
    connectors: dict[str, ConnectorPolicy] = {}
    for name, c in (raw.get("connectors") or {}).items():
        mode = c.get("mode", "review")
        if mode not in MODES:
            raise ValueError(f"connector {name}: invalid mode {mode!r}")
        tools = {}
        summaries = {}
        for tool, spec in (c.get("tools") or {}).items():
            if isinstance(spec, dict):
                tools[tool] = spec.get("class", WRITE)
                if "summary" in spec:
                    summaries[tool] = spec["summary"]
            else:
                tools[tool] = spec
        connectors[name] = ConnectorPolicy(
            name=name,
            url=c["url"],
            mode=mode,
            account=c.get("account", ""),
            tools=tools,
            summaries=summaries,
            default_unknown=c.get("default_unknown", WRITE),
            headers=c.get("headers") or {},
            write_per_hour=int(c["write_per_hour"]) if c.get("write_per_hour") is not None else None,
        )
    limits = raw.get("limits") or {}
    return Policy(
        connectors=connectors,
        write_per_hour=int(limits.get("write_per_hour", 20)),
        pending_expiry_hours=int(limits.get("pending_expiry_hours", 24)),
    )
