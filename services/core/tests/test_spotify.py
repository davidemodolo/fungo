"""Connecting Spotify: PKCE login with the user's own Client ID, tokens only in the vault."""

from __future__ import annotations

import base64
import hashlib
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from fungo_core import spotify
from fungo_core.app import create_app
from fungo_core.vault import Vault

KEY = "k" * 64
CID = "0123456789abcdef0123456789abcdef"


@pytest.fixture
def client(env, tmp_path, monkeypatch):
    env.vault = Vault(tmp_path / "secrets", KEY)
    seen = {}

    def fake(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/api/token":
            seen["token"] = parse_qs(req.content.decode())
            return httpx.Response(200, json={"access_token": "at", "refresh_token": "rt", "expires_in": 3600,
                                             "scope": spotify.SCOPES})
        if req.url.path.endswith("/me"):
            return httpx.Response(200, json={"id": "u1", "display_name": "Davide"})
        return httpx.Response(404)

    monkeypatch.setattr(spotify, "TRANSPORT", httpx.MockTransport(fake))
    c = TestClient(create_app(env, run_background=False))
    c.post("/api/setup/complete", json={"setup_token": "tok-123", "password": "correct horse"})
    c.seen = seen
    return c


def _start(client):
    r = client.post("/api/accounts/spotify/start", json={"client_id": CID.upper()})
    assert r.status_code == 200, r.text
    return parse_qs(urlparse(r.json()["url"]).query)


def test_login_round_trip(client, env):
    q = _start(client)
    assert q["client_id"] == [CID] and q["code_challenge_method"] == ["S256"]
    assert q["redirect_uri"] == ["https://fungo.test/api/accounts/spotify/callback"]
    client.cookies.clear()  # SameSite=Strict: Spotify's redirect arrives without the session
    r = client.get("/api/accounts/spotify/callback", params={"code": "c1", "state": q["state"][0]},
                   follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/#/apps?spotify=connected"
    verifier = client.seen["token"]["code_verifier"][0]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    assert challenge == q["code_challenge"][0]
    assert ("background", "spotify__check_connection", {}) in env.gk.calls
    saved = env.vault.get("spotify")
    assert saved["refresh_token"] == "rt" and saved["user"] == "Davide"
    client.post("/api/login", json={"password": "correct horse"})
    st = client.get("/api/accounts").json()["spotify"]
    assert st["connected"] and st["user"] == "Davide" and "rt" not in str(st)
    # The state is single use.
    r = client.get("/api/accounts/spotify/callback", params={"code": "c1", "state": q["state"][0]},
                   follow_redirects=False)
    assert "spotify_error" in r.headers["location"]


def test_failed_check_keeps_nothing(client, env):
    env.gk.responses["spotify__check_connection"] = {"status": "error", "result": "403"}
    q = _start(client)
    r = client.get("/api/accounts/spotify/callback", params={"code": "c", "state": q["state"][0]},
                   follow_redirects=False)
    assert "spotify_error" in r.headers["location"]
    assert env.vault.get("spotify") == {}


def test_denied_and_unknown_state(client, env):
    q = _start(client)
    r = client.get("/api/accounts/spotify/callback", params={"error": "access_denied", "state": q["state"][0]},
                   follow_redirects=False)
    assert "did+not+allow" in r.headers["location"]
    r = client.get("/api/accounts/spotify/callback", params={"code": "c", "state": "forged"}, follow_redirects=False)
    assert "expired" in r.headers["location"] and env.vault.get("spotify") == {}


def test_start_needs_a_session_and_a_real_client_id(client):
    assert client.post("/api/accounts/spotify/start", json={"client_id": "nope"}).status_code == 400
    client.cookies.clear()
    assert client.post("/api/accounts/spotify/start", json={"client_id": CID}).status_code == 401


def test_home_player_and_controls(client, env):
    assert client.get("/api/spotify/now").json() == {"connected": False}
    env.vault.put("spotify", {"refresh_token": "rt"})
    env.gk.responses["spotify__now_playing"] = {"status": "ok", "data": {
        "playing": True, "progress_ms": 1000, "duration_ms": 2000, "device": {"name": "Phone"},
        "item": {"name": "Song", "artists": "Band", "image": "https://i.scdn.co/image/ab67616d00001e02aaaa"}}}
    now = client.get("/api/spotify/now").json()
    assert now["active"] and now["device"] == "Phone"
    assert now["item"]["image"].startswith("/api/spotify/art?u=https%3A%2F%2Fi.scdn.co")
    env.gk.responses["spotify__now_playing"]["data"]["item"]["image"] = "https://evil.example/x.png"
    assert "image" not in client.get("/api/spotify/now").json()["item"]
    assert client.get("/api/spotify/art", params={"u": "https://evil.example/image/abcdef0123456789"}).status_code == 404
    assert client.post("/api/spotify/pause").json()["status"] == "ok"
    assert ("interactive", "spotify__pause", {}) in env.gk.calls
    assert client.post("/api/spotify/set_volume").status_code == 404
