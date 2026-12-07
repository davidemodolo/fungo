"""Spotify connector against a fake Web API: token refresh, playback, errors in plain words."""

from __future__ import annotations

import json
import time

import httpx
import pytest

from fungo_mcp import common, spotify

KEY = "k" * 64


class FakeSpotify:
    def __init__(self):
        self.calls: list[tuple[str, str, dict, dict]] = []
        self.token = "fresh"
        self.devices = [{"id": "d1", "name": "Phone", "type": "Smartphone", "is_active": False, "volume_percent": 60}]
        self.active = False

    def __call__(self, req: httpx.Request) -> httpx.Response:
        body = req.content.decode()
        self.calls.append((req.method, req.url.path, dict(req.url.params), {"body": body}))
        if req.url.path == "/api/token":
            assert "grant_type=refresh_token" in body and "client_id=cid" in body
            return httpx.Response(200, json={"access_token": self.token, "expires_in": 3600, "refresh_token": "r2"})
        if req.headers["authorization"] != f"Bearer {self.token}":
            return httpx.Response(401, json={"error": {"status": 401, "message": "The access token expired"}})
        p = req.url.path.removeprefix("/v1")
        if p == "/me":
            return httpx.Response(200, json={"id": "u1", "display_name": "Davide"})
        if p == "/me/player/devices":
            return httpx.Response(200, json={"devices": self.devices})
        if p == "/search":
            return httpx.Response(200, json={"tracks": {"items": [
                {"type": "track", "name": "Song", "uri": "spotify:track:abc", "artists": [{"name": "Band"}],
                 "album": {"name": "LP"}, "duration_ms": 201000}]}})
        if p == "/me/player/play":
            if not self.active and "device_id" not in req.url.params:
                return httpx.Response(404, json={"error": {"status": 404, "message": "Player command failed: No active device found",
                                                           "reason": "NO_ACTIVE_DEVICE"}})
            return httpx.Response(204)
        if p == "/me/player/pause":
            return httpx.Response(403, json={"error": {"status": 403, "message": "Premium required", "reason": "PREMIUM_REQUIRED"}})
        if p == "/me/player":
            return httpx.Response(204)
        return httpx.Response(404, json={"error": {"status": 404, "message": "unknown"}})


@pytest.fixture
def fake(tmp_path, monkeypatch):
    f = tmp_path / "credentials.enc"
    monkeypatch.setattr(common, "SECRET_FILE", f)
    monkeypatch.setenv("SECRETS_KEY", KEY)
    f.write_bytes(common.seal({"client_id": "cid", "access_token": "old", "refresh_token": "r1",
                               "expires_at": int(time.time()) + 3000}, KEY, "spotify"))
    api = FakeSpotify()
    monkeypatch.setattr(spotify, "TRANSPORT", httpx.MockTransport(api))
    return api, f


def test_not_connected(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "SECRET_FILE", tmp_path / "none.enc")
    with pytest.raises(common.NotConnected, match="Menu, Apps"):
        spotify.now_playing()


def test_expired_token_is_refreshed_and_saved(fake):
    api, f = fake
    assert spotify.check_connection() == {"ok": True, "user": "Davide", "devices": 1}
    saved = common.open_sealed(f.read_bytes(), KEY, "spotify")
    assert saved["access_token"] == "fresh" and saved["refresh_token"] == "r2"
    assert sum(1 for c in api.calls if c[1] == "/api/token") == 1


def test_nothing_playing(fake):
    assert spotify.now_playing()["playing"] is False


def test_play_by_name_falls_back_to_an_open_device(fake):
    api, _ = fake
    res = spotify.play("song by band")
    assert res["item"]["uri"] == "spotify:track:abc"
    plays = [c for c in api.calls if c[1] == "/v1/me/player/play"]
    assert plays[-1][2] == {"device_id": "d1"}
    assert json.loads(plays[-1][3]["body"]) == {"uris": ["spotify:track:abc"]}


def test_links_become_uris_without_search(fake):
    api, _ = fake
    api.active = True
    res = spotify.play("https://open.spotify.com/album/xyz?si=1")
    assert res["item"]["uri"] == "spotify:album:xyz"
    assert not [c for c in api.calls if c[1] == "/v1/search"]
    body = json.loads([c for c in api.calls if c[1] == "/v1/me/player/play"][-1][3]["body"])
    assert body == {"context_uri": "spotify:album:xyz"}


def test_premium_error_is_plain(fake):
    with pytest.raises(spotify.SpotifyError, match="needs Spotify Premium"):
        spotify.pause()


def test_search_limit_is_capped(fake):
    api, _ = fake
    spotify.search_music("x", limit=50)
    assert [c for c in api.calls if c[1] == "/v1/search"][-1][2]["limit"] == "10"
