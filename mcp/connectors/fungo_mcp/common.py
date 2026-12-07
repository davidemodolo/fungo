from __future__ import annotations

import base64
import json
import logging
import os
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from mcp.server.fastmcp import FastMCP

# httpx logs every URL at INFO. URLs can hold secrets (a private iCal address), so keep it quiet.
for _name in ("httpx", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)

SECRET_FILE = Path(os.environ.get("SECRET_FILE", "/run/fungo/credentials.enc"))


class NotConnected(RuntimeError):
    """The account is not connected yet: the message is shown to the user as is."""


def make_server(name: str) -> FastMCP:
    return FastMCP(name, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")),
                   stateless_http=True, json_response=True)


def account_key(master: str, name: str) -> bytes:
    """One key per account, derived from SECRETS_KEY: the same code runs in core (sealing)."""
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=b"fungo-secrets-v1",
                info=name.encode()).derive(master.encode())


def open_sealed(blob: bytes, master: str, name: str) -> dict:
    raw = base64.b64decode(blob)
    return json.loads(AESGCM(account_key(master, name)).decrypt(raw[:12], raw[12:], name.encode()))


def credentials(name: str) -> dict:
    """Credentials saved from the app (encrypted file), read on every call so a new login needs
    no restart. Returns {} when the account is not connected."""
    if not SECRET_FILE.exists():
        return {}
    return open_sealed(SECRET_FILE.read_bytes(), os.environ.get("SECRETS_KEY", ""), name)


def seal(data: dict, master: str, name: str) -> bytes:
    nonce = os.urandom(12)
    return base64.b64encode(nonce + AESGCM(account_key(master, name)).encrypt(
        nonce, json.dumps(data).encode(), name.encode()))


def save_credentials(name: str, data: dict) -> None:
    """Write back credentials that changed (a refreshed OAuth token). Only connectors whose folder
    is mounted read-write can do this. Atomic, because core may read the file at the same time."""
    tmp = SECRET_FILE.with_name(f".{os.getpid()}.{os.urandom(4).hex()}.tmp")
    tmp.write_bytes(seal(data, os.environ.get("SECRETS_KEY", ""), name))
    os.chmod(tmp, 0o600)
    tmp.replace(SECRET_FILE)
