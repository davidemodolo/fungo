"""Single user authentication: argon2 password hash in the DB, opaque session cookie."""

from __future__ import annotations

import hashlib
import secrets
import time
from collections import defaultdict, deque

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import HTTPException

from .config import cfg
from .db import DB

COOKIE = "fungo_session"
SESSION_DAYS = 30
ph = PasswordHasher()
_attempts: dict[str, deque] = defaultdict(deque)


def _h(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def set_password(db: DB, password: str) -> None:
    if len(password) < 8:
        raise ValueError("password must have at least 8 characters")
    db.set_setting("password_hash", ph.hash(password))


def check_rate(ip: str, limit: int = 5, window: int = 60) -> None:
    """Refuse when the address already failed `limit` times in the last `window` seconds."""
    q, now = _attempts[ip], time.time()
    while q and q[0] < now - window:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Too many attempts, wait a minute")


def record_failure(ip: str) -> None:
    _attempts[ip].append(time.time())


def verify_password(db: DB, password: str) -> bool:
    stored = db.get_setting("password_hash")
    if not stored:
        return False
    try:
        return ph.verify(stored, password)
    except VerifyMismatchError:
        return False


def new_session(db: DB) -> str:
    token = secrets.token_urlsafe(32)
    now = time.time()
    db.x("INSERT INTO sessions VALUES(?,?,?)", (_h(token), now, now + SESSION_DAYS * 86400))
    return token


def end_session(db: DB, token: str) -> None:
    db.x("DELETE FROM sessions WHERE token_hash=?", (_h(token),))


def valid_session(db: DB, token: str | None) -> bool:
    if not token:
        return False
    r = db.one("SELECT expires_at FROM sessions WHERE token_hash=?", (_h(token),))
    return bool(r and r["expires_at"] > time.time())


def cookie_args() -> dict:
    return {"key": COOKIE, "httponly": True, "secure": cfg.cookie_secure, "samesite": "strict",
            "max_age": SESSION_DAYS * 86400, "path": "/"}
