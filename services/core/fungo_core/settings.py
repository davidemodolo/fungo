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
    "cloud": {"enabled": False, "model": "anthropic/claude-sonnet-5.5", "api_key": "", "fallback": False},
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

CLOUD_KEYS = ("enabled", "model", "api_key", "fallback")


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
        s = _merge(self.base, self.db.get_setting("user", {}))
        s["cloud"] = {k: s["cloud"].get(k) for k in CLOUD_KEYS}  # drop keys of older versions
        return s

    def update(self, patch: dict[str, Any]) -> dict[str, Any]:
        cur = self.db.get_setting("user", {})
        cloud = patch.get("cloud")
        if isinstance(cloud, dict):
            cloud = {k: v for k, v in cloud.items() if k in CLOUD_KEYS}
            if cloud.get("api_key") in ("", None, "********"):
                cloud.pop("api_key", None)  # keep the stored key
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
        return cfg.cloud_base_url

    @property
    def configured(self) -> bool:
        return bool(self.db.get_setting("setup_done", False))
