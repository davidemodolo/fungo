"""Runtime settings: defaults come from config/proactive.yaml and the environment; the UI
overrides them through the settings table. Secrets are masked when read through the API."""

from __future__ import annotations

import copy
from typing import Any

import yaml

from .config import cfg
from .db import DB

DEFAULTS: dict[str, Any] = {
    "language": cfg.assistant_language,
    "cloud": {"enabled": False, "provider": "", "model": "", "api_key": "", "base_url": "",
              "fallback": False},
    "proactive": {
        "enabled": True,
        "collect_interval_min": 10,
        "process_interval_min": 5,
        "push_min_priority": 2,
        "max_notifications_per_day": 6,
        "quiet_hours": {"start": "22:00", "end": "07:30"},
        "digest_time": "08:00",
        "sources": {"mail": True, "calendar": True, "notes": True},
        "batch_size": 8,
    },
    "dreaming": {"enabled": True, "time": "03:30"},
    "ui": {"theme": "auto"},
}

PROVIDERS = {
    "anthropic": "https://api.anthropic.com/v1",
    "openai": "https://api.openai.com/v1",
    "openrouter": "https://openrouter.ai/api/v1",
}


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def load_yaml_defaults() -> dict[str, Any]:
    f = cfg.config_dir / "proactive.yaml"
    try:
        raw = yaml.safe_load(f.read_text()) or {}
    except FileNotFoundError:
        raw = {}
    return _merge(DEFAULTS, {"proactive": raw.get("proactive", {})})


class Settings:
    def __init__(self, db: DB):
        self.db = db
        self.base = load_yaml_defaults()

    def all(self) -> dict[str, Any]:
        return _merge(self.base, self.db.get_setting("user", {}))

    def update(self, patch: dict[str, Any]) -> dict[str, Any]:
        cur = self.db.get_setting("user", {})
        cloud = patch.get("cloud")
        if isinstance(cloud, dict) and cloud.get("api_key") in ("", None, "********"):
            cloud = {k: v for k, v in cloud.items() if k != "api_key"}  # keep the stored key
            patch = {**patch, "cloud": cloud}
        merged = _merge(cur, patch)
        self.db.set_setting("user", merged)
        return self.public()

    def public(self) -> dict[str, Any]:
        s = self.all()
        if s["cloud"].get("api_key"):
            s["cloud"]["api_key"] = "********"
        return s

    def cloud_base_url(self) -> str:
        c = self.all()["cloud"]
        return c.get("base_url") or PROVIDERS.get(c.get("provider", ""), "")

    @property
    def configured(self) -> bool:
        return bool(self.db.get_setting("setup_done", False))
