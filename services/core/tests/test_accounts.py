from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from fungo_core import accounts
from fungo_core.app import create_app
from fungo_core.config import cfg
from fungo_core.vault import Vault

KEY = "k" * 64
GMAIL = {"provider": "gmail", "address": "me@gmail.com", "password": "abcd efgh ijkl mnop"}


@pytest.fixture
def client(env, tmp_path, monkeypatch):
    env.vault = Vault(tmp_path / "secrets", KEY)
    return TestClient(create_app(env, run_background=False))


def test_vault_seals_each_account_with_its_own_key(tmp_path):
    v = Vault(tmp_path, KEY)
    v.put("mail", {"password": "s3cret"})
    blob = (tmp_path / "mail" / "credentials.enc").read_bytes()
    assert b"s3cret" not in blob
    assert v.get("mail") == {"password": "s3cret"}
    # the calendar key cannot open the mail file, even if the file were mounted in the wrong place
    (tmp_path / "calendar").mkdir()
    (tmp_path / "calendar" / "credentials.enc").write_bytes(blob)
    with pytest.raises(Exception):  # noqa: B017
        v.get("calendar")
    with pytest.raises(Exception):  # noqa: B017
        Vault(tmp_path, "x" * 64).get("mail")


def test_connector_side_opens_what_core_sealed(tmp_path, monkeypatch):
    """The connectors carry a copy of the key derivation: both sides must agree."""
    import importlib.util
    import pathlib
    path = pathlib.Path(__file__).parents[3] / "mcp/connectors/fungo_mcp/common.py"
    spec = importlib.util.spec_from_file_location("connector_common", path)
    try:
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except ModuleNotFoundError:
        pytest.skip("mcp package not installed in this environment")
    Vault(tmp_path, KEY).put("mail", {"user": "me"})
    assert mod.open_sealed((tmp_path / "mail" / "credentials.enc").read_bytes(), KEY, "mail") == {"user": "me"}


def test_presets_fill_servers_and_clean_the_app_password():
    a = accounts.build_mail(GMAIL)
    assert a["imap_host"] == "imap.gmail.com" and a["password"] == "abcdefghijklmnop"
    assert accounts.build_mail({"provider": "icloud", "address": "a@icloud.com", "password": "x"})["smtp_security"] == "starttls"
    for bad in ({**GMAIL, "address": "nope"}, {**GMAIL, "password": ""}, {**GMAIL, "provider": "aol"},
                {"provider": "other", "address": "a@b.it", "password": "p", "imap_host": "bad host!", "smtp_host": "x.it"}):
        with pytest.raises(accounts.AccountError):
            accounts.build_mail(bad)
    cal = accounts.build_calendar({"provider": "gmail", "ics_url": "webcal://calendar.google.com/x/basic.ics"})
    assert cal == {"provider": "gmail", "kind": "ics", "ics_url": "https://calendar.google.com/x/basic.ics"}
    with pytest.raises(accounts.AccountError):
        accounts.build_calendar({"provider": "gmail", "ics_url": "http://insecure.example/x.ics"})
    assert accounts.build_calendar({"provider": "icloud", "user": "a@icloud.com", "password": "p"})["url"] == "https://caldav.icloud.com"


def test_wizard_connects_with_the_setup_token_and_never_shows_the_password(client, env):
    assert client.get("/api/accounts").status_code == 403
    h = {"x-setup-token": "tok-123"}
    r = client.put("/api/accounts/mail", json=GMAIL, headers=h)
    assert r.status_code == 200, r.text
    assert ("background", "mail__check_connection", {}) in env.gk.calls
    st = client.get("/api/accounts", headers=h).json()
    assert st["mail"] == {"connected": True, "provider": "gmail", "address": "me@gmail.com"}
    assert "abcd" not in client.get("/api/accounts", headers=h).text
    assert env.vault.get("mail")["password"] == "abcdefghijklmnop"


def test_failed_check_keeps_the_previous_login(client, env):
    h = {"x-setup-token": "tok-123"}
    client.put("/api/accounts/mail", json=GMAIL, headers=h)
    env.gk.responses["mail__check_connection"] = {"status": "error", "result": "connector error: [AUTHENTICATIONFAILED] Invalid credentials"}
    r = client.put("/api/accounts/mail", json={**GMAIL, "address": "other@gmail.com"}, headers=h)
    assert r.status_code == 400 and "refused the login" in r.json()["detail"]
    assert env.vault.get("mail")["address"] == "me@gmail.com"


def test_after_setup_only_a_session_can_touch_accounts(client, env):
    client.post("/api/setup/complete", json={"setup_token": "tok-123", "password": "correct horse"})
    client.cookies.clear()
    assert client.get("/api/accounts", headers={"x-setup-token": "tok-123"}).status_code == 401
    client.post("/api/login", json={"password": "correct horse"})
    assert client.put("/api/accounts/mail", json=GMAIL).status_code == 200
    assert client.delete("/api/accounts/mail").json() == {"connected": False}
    assert client.get("/api/accounts").json()["mail"] == {"connected": False}


def test_missing_key_is_explained(client, env):
    env.vault = Vault(cfg.secrets_dir, "")
    r = client.put("/api/accounts/mail", json=GMAIL, headers={"x-setup-token": "tok-123"})
    assert r.status_code == 503 and "make init" in r.json()["detail"]
