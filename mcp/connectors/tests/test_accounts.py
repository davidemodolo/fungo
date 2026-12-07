"""Connected accounts: sealed credentials, and the calendar against a real CalDAV server (Radicale)."""

from __future__ import annotations

import base64
import json
import os
import socket
import subprocess
import sys
import time

import caldav
import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from fungo_mcp import calendars, common, mail

KEY = "k" * 64


def seal(path, name, data):
    nonce = os.urandom(12)
    ct = AESGCM(common.account_key(KEY, name)).encrypt(nonce, json.dumps(data).encode(), name.encode())
    path.write_bytes(base64.b64encode(nonce + ct))


@pytest.fixture
def secret(tmp_path, monkeypatch):
    f = tmp_path / "credentials.enc"
    monkeypatch.setattr(common, "SECRET_FILE", f)
    monkeypatch.setenv("SECRETS_KEY", KEY)
    for k in ("IMAP_HOST", "ICS_URL"):
        monkeypatch.delenv(k, raising=False)
    return f


def test_not_connected_is_a_clear_message(secret):
    with pytest.raises(common.NotConnected, match="Menu, Apps"):
        mail._acct()
    with pytest.raises(common.NotConnected):
        calendars.list_events()


def test_mail_reads_the_sealed_account_and_falls_back_to_env(secret, monkeypatch):
    seal(secret, "mail", {"imap_host": "imap.example.com", "user": "me", "password": "p"})
    assert mail._acct()["imap_host"] == "imap.example.com"
    secret.unlink()
    monkeypatch.setenv("IMAP_HOST", "legacy.example.com")
    assert mail._acct()["imap_host"] == "legacy.example.com"


def test_a_file_sealed_for_another_account_is_refused(secret):
    seal(secret, "calendar", {"kind": "ics", "ics_url": "https://x"})
    with pytest.raises(Exception):  # noqa: B017
        mail._acct()


@pytest.fixture(scope="module")
def radicale(tmp_path_factory):
    root = tmp_path_factory.mktemp("radicale")
    (root / "users").write_text("me:pw\n")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    (root / "config").write_text(f"""[server]
hosts = 127.0.0.1:{port}
[auth]
type = htpasswd
htpasswd_filename = {root / "users"}
htpasswd_encryption = plain
[storage]
filesystem_folder = {root / "data"}
""")
    proc = subprocess.Popen([sys.executable, "-m", "radicale", "--config", str(root / "config")],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}/"
    for _ in range(50):
        try:
            caldav.DAVClient(url=url, username="me", password="pw").principal().make_calendar(name="Personal")
            break
        except Exception:  # noqa: BLE001
            time.sleep(0.1)
    yield url
    proc.terminate()


def test_caldav_create_then_list(secret, radicale):
    seal(secret, "calendar", {"kind": "caldav", "url": radicale, "user": "me", "password": "pw"})
    assert calendars.check_connection()["ok"] is True
    start = time.strftime("%Y-%m-%dT%H:00", time.localtime(time.time() + 3 * 3600))
    out = calendars.create_event("Dentist", start, location="Via Roma 1")
    assert out["created"] is True
    events = calendars.list_events(1)
    assert [e["title"] for e in events] == ["Dentist"] and events[0]["location"] == "Via Roma 1"


def test_caldav_wrong_password_fails(secret, radicale):
    seal(secret, "calendar", {"kind": "caldav", "url": radicale, "user": "me", "password": "nope"})
    with pytest.raises(Exception):  # noqa: B017
        calendars.check_connection()


def test_ics_calendar_cannot_create(secret):
    seal(secret, "calendar", {"kind": "ics", "ics_url": "https://calendar.example/basic.ics"})
    with pytest.raises(common.NotConnected, match="read only"):
        calendars.create_event("x", "2026-12-10T10:00")
