"""Connecting Spotify with the user's own app: OAuth authorization code with PKCE, no secret.

Spotify gives one app per developer at most 5 users in Development Mode, and an app shared by
the project would need Extended Quota (companies only), so every user creates their own app and
pastes its Client ID (ADR 0012). The tokens go to the vault; the connector refreshes them."""

from __future__ import annotations

import base64
import hashlib
import os
import re
import secrets
import time
from typing import Any
from urllib.parse import urlencode

import httpx

from .config import cfg
from .gk import Gatekeeper
from .vault import Vault

ACCOUNTS = os.environ.get("SPOTIFY_ACCOUNTS_URL", "https://accounts.spotify.com")
API = os.environ.get("SPOTIFY_API_URL", "https://api.spotify.com/v1")
SCOPES = ("user-read-playback-state user-modify-playback-state user-read-currently-playing "
          "user-read-recently-played playlist-read-private playlist-read-collaborative")
CLIENT_ID = re.compile(r"^[0-9a-f]{32}$")
PENDING_TTL = 600
TRANSPORT: httpx.AsyncBaseTransport | None = None  # tests put a fake Spotify here


class SpotifyError(ValueError):
    """Shown to the user as is."""


def redirect_uri(public_url: str) -> str:
    return f"{public_url.rstrip('/')}/api/accounts/spotify/callback"


class SpotifyLogin:
    def __init__(self):
        self._pending: dict[str, tuple[str, str, float]] = {}  # state -> (verifier, client_id, time)

    def start(self, client_id: str) -> str:
        """Return the Spotify address to open. The state ties the callback to this request."""
        client_id = client_id.strip().lower()
        if not CLIENT_ID.match(client_id):
            raise SpotifyError("That is not a Client ID: it is 32 letters and digits, in your app's "
                               "Settings on developer.spotify.com.")
        if not cfg.public_url:
            raise SpotifyError("PUBLIC_URL is missing in .env: run make init.")
        now = time.time()
        self._pending = {s: p for s, p in self._pending.items() if now - p[2] < PENDING_TTL}
        state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        self._pending[state] = (verifier, client_id, now)
        return f"{ACCOUNTS}/authorize?" + urlencode({
            "client_id": client_id, "response_type": "code", "redirect_uri": redirect_uri(cfg.public_url),
            "scope": SCOPES, "state": state, "code_challenge_method": "S256", "code_challenge": challenge})

    async def finish(self, vault: Vault, gk: Gatekeeper, code: str, state: str,
                     error: str = "") -> dict[str, Any]:
        """Exchange the code, save the tokens, test through the gatekeeper, roll back on failure."""
        pending = self._pending.pop(state, None)
        if not pending or time.time() - pending[2] > PENDING_TTL:
            raise SpotifyError("This login link expired. Start again from Menu, Apps.")
        if error:
            raise SpotifyError("You did not allow access on Spotify." if error == "access_denied"
                               else f"Spotify stopped the login: {error[:80]}")
        verifier, client_id, _ = pending
        async with httpx.AsyncClient(timeout=20, transport=TRANSPORT) as c:
            r = await c.post(f"{ACCOUNTS}/api/token", data={
                "grant_type": "authorization_code", "code": code, "client_id": client_id,
                "redirect_uri": redirect_uri(cfg.public_url), "code_verifier": verifier})
            if r.status_code >= 400:
                raise SpotifyError("Spotify refused the login. Check that the Redirect URI in your app "
                                   f"is exactly {redirect_uri(cfg.public_url)}")
            t = r.json()
            me = await c.get(f"{API}/me", headers={"authorization": f"Bearer {t['access_token']}"})
        if me.status_code == 403:
            raise SpotifyError("Spotify refused this account. Add it in your app's User Management "
                               "on developer.spotify.com (the app owner also needs Premium).")
        profile = me.json() if me.status_code < 400 else {}
        acct = {"client_id": client_id, "access_token": t["access_token"], "refresh_token": t["refresh_token"],
                "expires_at": int(time.time()) + int(t.get("expires_in", 3600)), "scope": t.get("scope", ""),
                "user": profile.get("display_name") or profile.get("id", "")}
        previous = vault.raw("spotify")
        vault.put("spotify", acct)
        try:
            res = await gk.call("background", "spotify__check_connection", {})
        except Exception as e:  # noqa: BLE001
            res = {"status": "error", "result": str(e)}
        if res.get("status") != "ok":
            vault.restore("spotify", previous)
            raise SpotifyError("The connection test failed: " + str(res.get("result") or res.get("message"))[:200])
        return public(acct)


def public(acct: dict[str, Any]) -> dict[str, Any]:
    """What the app may see: never the tokens."""
    if not acct:
        return {"connected": False}
    return {"connected": True, "user": acct.get("user", ""), "client_id": acct.get("client_id", "")}


# ---- Home player ------------------------------------------------------------------------------
CONTROLS = {"play", "pause", "next_track", "previous_track"}
# Covers come from Spotify's image CDN. The page's CSP allows only its own origin, so core fetches
# them (signed in only); only this exact address shape is fetched, so it cannot be used as a proxy.
ART = re.compile(r"^https://i\.scdn\.co/image/[0-9a-f]{16,64}$")


def for_home(data: dict[str, Any]) -> dict[str, Any]:
    """now_playing as the Home card needs it, the cover rewritten to our proxy."""
    item = dict(data.get("item") or {})
    if not item:
        return {"connected": True, "active": False}
    if ART.match(item.get("image", "")):
        item["image"] = "/api/spotify/art?" + urlencode({"u": item["image"]})
    else:
        item.pop("image", None)
    dev = data.get("device") or {}
    return {"connected": True, "active": True, "playing": bool(data.get("playing")), "item": item,
            "device": dev.get("name", ""), "progress_ms": data.get("progress_ms", 0),
            "duration_ms": data.get("duration_ms", 0)}


async def art(url: str) -> tuple[bytes, str]:
    if not ART.match(url):
        raise SpotifyError("Not a Spotify cover.")
    async with httpx.AsyncClient(timeout=15, transport=TRANSPORT) as c:
        r = await c.get(url)
    ctype = r.headers.get("content-type", "")
    if r.status_code != 200 or not ctype.startswith("image/") or len(r.content) > 2_000_000:
        raise SpotifyError("Cover not available.")
    return r.content, ctype
