"""Account credentials (mail password, calendar, OAuth tokens) saved from the app.

Each account is one file, data/secrets/<name>/credentials.enc, sealed with AES-GCM under a key
derived from SECRETS_KEY (.env). Each connector container mounts only its own folder read only,
so the mail connector never sees the calendar password. See ADR 0010."""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

ACCOUNTS = ("mail", "calendar", "spotify")


def account_key(master: str, name: str) -> bytes:
    # Same derivation as mcp/connectors/fungo_mcp/common.py.
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=b"fungo-secrets-v1",
                info=name.encode()).derive(master.encode())


class Vault:
    def __init__(self, root: Path, master: str):
        self.root, self.master = root, master

    def _file(self, name: str) -> Path:
        if name not in ACCOUNTS:
            raise ValueError(f"unknown account {name}")
        return self.root / name / "credentials.enc"

    @property
    def ready(self) -> bool:
        return len(self.master) >= 16

    def get(self, name: str) -> dict:
        f = self._file(name)
        if not f.exists():
            return {}
        raw = base64.b64decode(f.read_bytes())
        return json.loads(AESGCM(account_key(self.master, name)).decrypt(raw[:12], raw[12:], name.encode()))

    def raw(self, name: str) -> bytes | None:
        f = self._file(name)
        return f.read_bytes() if f.exists() else None

    def put(self, name: str, data: dict) -> None:
        if not self.ready:
            raise RuntimeError("SECRETS_KEY is missing in .env: run make init")
        f = self._file(name)
        f.parent.mkdir(parents=True, exist_ok=True)
        nonce = os.urandom(12)
        sealed = nonce + AESGCM(account_key(self.master, name)).encrypt(
            nonce, json.dumps(data).encode(), name.encode())
        self.restore(name, base64.b64encode(sealed))

    def restore(self, name: str, blob: bytes | None) -> None:
        """Write (or delete, with None) atomically: connectors may read at the same moment."""
        f = self._file(name)
        if blob is None:
            f.unlink(missing_ok=True)
            return
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_bytes(blob)
        os.chmod(tmp, 0o600)
        tmp.replace(f)

    def delete(self, name: str) -> None:
        self._file(name).unlink(missing_ok=True)
