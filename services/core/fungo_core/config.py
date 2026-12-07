"""Static configuration from the environment. Runtime preferences live in the settings table."""

from __future__ import annotations

import os
from pathlib import Path


class Cfg:
    data_dir = Path(os.environ.get("DATA_DIR", "/data"))
    config_dir = Path(os.environ.get("CONFIG_DIR", "/config"))
    sqush_url = os.environ.get("SQUSH_URL", "http://sqush:8080")
    local_model = os.environ.get("LOCAL_MODEL", "qwen4-35b-a3b-vision")
    # The only cloud provider is OpenRouter (ADR 0002). Tests point this at a fake server.
    cloud_base_url = os.environ.get("CLOUD_BASE_URL", "https://openrouter.ai/api/v1")
    embeddings_url = os.environ.get("EMBEDDINGS_URL", "http://embeddings:8080")
    embed_model = os.environ.get("EMBED_MODEL", "embedding")
    whisper_url = os.environ.get("WHISPER_URL", "http://whisper:8000")
    gatekeeper_url = os.environ.get("GATEKEEPER_URL", "http://gatekeeper:8100")
    gk_interactive = os.environ.get("GATEKEEPER_TOKEN_INTERACTIVE", "")
    gk_background = os.environ.get("GATEKEEPER_TOKEN_BACKGROUND", "")
    gk_admin = os.environ.get("GATEKEEPER_TOKEN_ADMIN", "")
    internal_token = os.environ.get("INTERNAL_TOKEN", "")
    setup_token = os.environ.get("SETUP_TOKEN", "")
    secrets_key = os.environ.get("SECRETS_KEY", "")
    secrets_dir = Path(os.environ.get("SECRETS_DIR", "/secrets"))
    demo_accounts = os.environ.get("DEMO_ACCOUNTS", "false").lower() == "true"
    ntfy_url = os.environ.get("NTFY_URL", "http://ntfy:80")
    ntfy_token = os.environ.get("NTFY_TOKEN", "")
    ntfy_user = os.environ.get("NTFY_USER", "fungo")
    ntfy_password = os.environ.get("NTFY_PASSWORD", "")
    ntfy_public_url = os.environ.get("NTFY_PUBLIC_URL", "")
    ntfy_topic = os.environ.get("NTFY_TOPIC", "fungo")
    public_url = os.environ.get("PUBLIC_URL", "")
    telegram_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    telegram_user = os.environ.get("TELEGRAM_ALLOWED_USER_ID", "")
    tz = os.environ.get("TZ", "Europe/Rome")
    assistant_language = os.environ.get("ASSISTANT_LANGUAGE", "it")
    cookie_secure = os.environ.get("COOKIE_SECURE", "true").lower() == "true"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "core.sqlite"

    @property
    def memory_dir(self) -> Path:
        return self.data_dir / "memory"


cfg = Cfg()
