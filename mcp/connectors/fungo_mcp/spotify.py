"""Spotify connector: what is playing, search, playlists, and playback control.

Uses the Spotify Web API with the user's own app (Development Mode, PKCE, no client secret, see
ADR 0012). The login is done in the app by core; this connector keeps the access token fresh and
writes the refreshed token back to its own sealed file, so its folder is mounted read-write.

Playback needs Spotify Premium and a device where Spotify is open (phone, computer, speaker)."""

from __future__ import annotations

import os
import time
from typing import Any

import httpx

from .common import NotConnected, credentials, make_server, save_credentials

mcp = make_server("spotify")
API = os.environ.get("SPOTIFY_API_URL", "https://api.spotify.com/v1")
ACCOUNTS = os.environ.get("SPOTIFY_ACCOUNTS_URL", "https://accounts.spotify.com")
KINDS = ("track", "album", "artist", "playlist")
TRANSPORT: httpx.BaseTransport | None = None  # tests put a fake Spotify here


def _http() -> httpx.Client:
    return httpx.Client(timeout=20, transport=TRANSPORT)


class SpotifyError(RuntimeError):
    """Shown to the user as is."""


def _acct() -> dict:
    a = credentials("spotify")
    if not a.get("refresh_token"):
        raise NotConnected("Spotify is not connected yet. Connect it in Menu, Apps.")
    return a


def _refresh(a: dict) -> dict:
    with _http() as c:
        r = c.post(f"{ACCOUNTS}/api/token", data={
            "grant_type": "refresh_token", "refresh_token": a["refresh_token"], "client_id": a["client_id"]})
    if r.status_code in (400, 401):
        raise NotConnected("Spotify refused the saved login (it was revoked or expired). "
                           "Connect Spotify again in Menu, Apps.")
    r.raise_for_status()
    t = r.json()
    a = {**a, "access_token": t["access_token"], "expires_at": int(time.time()) + int(t.get("expires_in", 3600)),
         # Spotify may rotate the refresh token; when it does not send one, the old one stays valid.
         "refresh_token": t.get("refresh_token") or a["refresh_token"]}
    save_credentials("spotify", a)
    return a


def _token(force: bool = False) -> str:
    a = _acct()
    if force or not a.get("access_token") or a.get("expires_at", 0) < time.time() + 60:
        a = _refresh(a)
    return a["access_token"]


def _explain(r: httpx.Response) -> str:
    try:
        err = r.json().get("error", {})
    except ValueError:
        err = {}
    reason = err.get("reason", "") if isinstance(err, dict) else ""
    msg = err.get("message", "") if isinstance(err, dict) else str(err)
    if reason == "NO_ACTIVE_DEVICE" or (r.status_code == 404 and "device" in msg.lower()):
        return "No Spotify device is active. Open Spotify on your phone or computer, then try again."
    if reason == "PREMIUM_REQUIRED":
        return "Controlling playback needs Spotify Premium."
    if r.status_code == 403:
        return ("Spotify refused the request. In Development Mode only the people added in the app's "
                "User Management (at most 5) can use it, and the app owner needs Premium.")
    if r.status_code == 429:
        return "Spotify asks to slow down. Try again in a minute."
    return f"Spotify error {r.status_code}: {msg or r.text[:200]}"


def _call(method: str, path: str, **kw) -> Any:
    """One API call, refreshing the token once if Spotify says it expired."""
    for attempt in (0, 1):
        with _http() as c:
            r = c.request(method, f"{API}{path}",
                          headers={"authorization": f"Bearer {_token(force=attempt == 1)}"}, **kw)
        if r.status_code == 401 and attempt == 0:
            continue
        break
    if r.status_code >= 400:
        raise SpotifyError(_explain(r))
    if r.status_code == 204 or not r.content:
        return None
    return r.json()


# ---- shaping ------------------------------------------------------------------------------------

def _names(xs) -> str:
    return ", ".join(x.get("name", "") for x in xs or [])


def _item(x: dict | None) -> dict:
    """A track, album, artist, playlist or episode in a few fields."""
    if not x:
        return {}
    out = {"type": x.get("type", ""), "name": x.get("name", ""), "uri": x.get("uri", "")}
    if x.get("artists"):
        out["artists"] = _names(x["artists"])
    if x.get("album"):
        out["album"] = x["album"].get("name", "")
    if x.get("show"):
        out["show"] = x["show"].get("name", "")
    if x.get("owner"):
        out["owner"] = x["owner"].get("display_name", "")
    if x.get("duration_ms"):
        out["duration"] = _mmss(x["duration_ms"])
    if img := _image(x.get("images") or (x.get("album") or {}).get("images") or (x.get("show") or {}).get("images")):
        out["image"] = img
    return out


def _image(images: list | None) -> str:
    """The smallest cover that is still at least 200 px wide (Spotify lists them large first)."""
    ok = [i for i in images or [] if i and i.get("url")]
    big = [i for i in ok if (i.get("width") or 0) >= 200]
    return (big[-1] if big else ok[0])["url"] if ok else ""


def _mmss(ms: int) -> str:
    s = int(ms or 0) // 1000
    return f"{s // 60}:{s % 60:02d}"


def _device(d: dict) -> dict:
    return {"id": d.get("id"), "name": d.get("name", ""), "type": d.get("type", ""),
            "active": bool(d.get("is_active")), "volume": d.get("volume_percent")}


# ---- read tools ---------------------------------------------------------------------------------

@mcp.tool()
def now_playing() -> dict:
    """What is playing on Spotify right now, on which device, and the playback state."""
    p = _call("GET", "/me/player", params={"additional_types": "track,episode"})
    if not p:
        return {"playing": False, "message": "Nothing is playing and no device is active."}
    item = p.get("item") or {}
    return {"playing": bool(p.get("is_playing")), "item": _item(item),
            "progress": _mmss(p.get("progress_ms") or 0), "progress_ms": p.get("progress_ms") or 0,
            "duration_ms": item.get("duration_ms") or 0, "device": _device(p.get("device") or {}),
            "shuffle": p.get("shuffle_state"), "repeat": p.get("repeat_state")}


@mcp.tool()
def list_devices() -> list[dict]:
    """The devices where Spotify is open (phone, computer, speakers) and which one is active."""
    return [_device(d) for d in (_call("GET", "/me/player/devices") or {}).get("devices", [])]


@mcp.tool()
def search_music(query: str, kind: str = "track", limit: int = 5) -> list[dict]:
    """Search Spotify. kind is track, album, artist or playlist. At most 10 results."""
    if kind not in KINDS:
        raise SpotifyError(f"kind must be one of {', '.join(KINDS)}.")
    res = _call("GET", "/search", params={"q": query[:200], "type": kind, "limit": max(1, min(limit, 10))})
    return [_item(x) for x in (res or {}).get(f"{kind}s", {}).get("items", []) if x]


@mcp.tool()
def my_playlists(limit: int = 20) -> list[dict]:
    """The user's playlists (own and followed)."""
    res = _call("GET", "/me/playlists", params={"limit": max(1, min(limit, 50))})
    return [_item(x) for x in (res or {}).get("items", []) if x]


@mcp.tool()
def recently_played(limit: int = 10) -> list[dict]:
    """Tracks played recently, newest first."""
    res = _call("GET", "/me/player/recently-played", params={"limit": max(1, min(limit, 50))})
    return [{**_item(x.get("track")), "played_at": x.get("played_at", "")} for x in (res or {}).get("items", [])]


@mcp.tool()
def check_connection() -> dict:
    """Check the Spotify login and count the available devices."""
    me = _call("GET", "/me") or {}
    devices = (_call("GET", "/me/player/devices") or {}).get("devices", [])
    return {"ok": True, "user": me.get("display_name") or me.get("id", ""), "devices": len(devices)}


# ---- playback (writes) ----------------------------------------------------------------------------

def _resolve(what: str, kind: str) -> dict:
    """A Spotify URI or link as is, otherwise the first search result of that kind."""
    what = what.strip()
    if what.startswith("https://open.spotify.com/"):
        parts = what.split("?")[0].rstrip("/").split("/")
        what = f"spotify:{parts[-2]}:{parts[-1]}"
    if what.startswith("spotify:"):
        return {"type": what.split(":")[1], "uri": what, "name": what}
    found = search_music(what, kind, 1)
    if not found:
        raise SpotifyError(f"Nothing found on Spotify for \"{what}\".")
    return found[0]


def _with_device(method: str, path: str, **kw) -> Any:
    """Run a playback call; with no active device, use the first device that is open."""
    try:
        return _call(method, path, **kw)
    except SpotifyError as e:
        if "No Spotify device is active" not in str(e):
            raise
        devices = (_call("GET", "/me/player/devices") or {}).get("devices", [])
        if not devices:
            raise
        params = {**kw.pop("params", {}), "device_id": devices[0]["id"]}
        return _call(method, path, params=params, **kw)


@mcp.tool()
def play(what: str = "", kind: str = "track") -> dict:
    """Play music. what is a song, album, artist or playlist name (searched with kind), a Spotify
    URI or link. Empty what resumes the current playback."""
    if not what.strip():
        _with_device("PUT", "/me/player/play")
        return {"playing": True, "resumed": True}
    if kind not in KINDS:
        raise SpotifyError(f"kind must be one of {', '.join(KINDS)}.")
    item = _resolve(what, kind)
    body = {"uris": [item["uri"]]} if item["type"] in ("track", "episode") else {"context_uri": item["uri"]}
    _with_device("PUT", "/me/player/play", json=body)
    return {"playing": True, "item": item}


@mcp.tool()
def pause() -> dict:
    """Pause playback."""
    _call("PUT", "/me/player/pause")
    return {"paused": True}


@mcp.tool()
def next_track() -> dict:
    """Skip to the next track."""
    _call("POST", "/me/player/next")
    return {"skipped": "next"}


@mcp.tool()
def previous_track() -> dict:
    """Go back to the previous track."""
    _call("POST", "/me/player/previous")
    return {"skipped": "previous"}


@mcp.tool()
def set_volume(percent: int) -> dict:
    """Set the volume of the active device, 0 to 100."""
    v = max(0, min(int(percent), 100))
    _call("PUT", "/me/player/volume", params={"volume_percent": v})
    return {"volume": v}


@mcp.tool()
def add_to_queue(what: str) -> dict:
    """Add a song (name, Spotify URI or link) to the queue."""
    item = _resolve(what, "track")
    if item["type"] not in ("track", "episode"):
        raise SpotifyError("Only songs and episodes can be added to the queue.")
    _with_device("POST", "/me/player/queue", params={"uri": item["uri"]})
    return {"queued": item}


@mcp.tool()
def transfer_playback(device: str, play: bool = True) -> dict:
    """Move playback to another device, by name (as in list_devices)."""
    devices = (_call("GET", "/me/player/devices") or {}).get("devices", [])
    match = [d for d in devices if device.lower() in d.get("name", "").lower()]
    if not match:
        names = ", ".join(d.get("name", "") for d in devices) or "none"
        raise SpotifyError(f"No device called \"{device}\". Open devices: {names}.")
    _call("PUT", "/me/player", json={"device_ids": [match[0]["id"]], "play": play})
    return {"device": match[0].get("name"), "playing": play}


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
