# 0012: Spotify with the user's own app

Status: accepted.

## Context
People ask an assistant for music: "play something calm", "what is this song", "skip". Spotify is
the common case. Its Web API rules (February 2026):

- An app in **Development Mode** serves at most 5 Spotify accounts, added by hand in its User
  Management, and its owner must have Premium. Some endpoints were removed (batch lookups,
  browse, other users' playlists); search returns at most 10 results.
- **Extended Quota** (unlimited users) is granted only to registered businesses with a commercial
  case. A project like Fungo cannot get it, so it cannot ship one shared Client ID.
- Playback control needs Premium in any case.

The alternatives without a developer app are weaker: MPRIS (`playerctl`) only sees a player on
this computer and needs the session D-Bus in a container; librespot or spotifyd turn the PC into a
Spotify Connect speaker, are niche and sit in a grey zone of Spotify's terms; Last.fm only reads
what was played.

## Decision
- **Bring your own app.** Menu, Apps, Spotify shows three steps: create an app on
  developer.spotify.com, add the Redirect URI shown (`<PUBLIC_URL>/api/accounts/spotify/callback`),
  tick Web API, then paste the Client ID. Spotify accepts `http://127.0.0.1:<port>` and HTTPS
  addresses, so both `make pc-up` and the Tailscale name work; add both URIs to use both.
- **Authorization code with PKCE**: no client secret is ever stored. Core keeps the PKCE verifier
  and a single use `state` in memory for 10 minutes. The session cookie is `SameSite=Strict`, so
  it is not sent on Spotify's redirect back: the `state`, created by a signed in request, is what
  authorizes the callback.
- **Tokens in the vault** (ADR 0010), file `secrets/spotify`. Unlike mail and calendar, the
  Spotify connector mounts its folder **read-write**: access tokens last one hour, and the
  connector refreshes them and writes the new token back (atomic replace, sealed with the same key).
- **Tools**: reading (now playing, devices, search, own playlists, recently played) and playback
  (play, pause, next, previous, volume, queue, move to another device). No tool creates or edits
  playlists yet.
- **Permissions**: the connector starts in *Free*, because waiting for an approval to pause a song
  is useless and every playback change is undone in one tap. It has its own write budget
  (`write_per_hour: 120` in `policy.yaml`), so skipping songs never uses up the shared budget that
  protects mail and calendar. The user can still set it to *Ask first* or *Read only*. Background
  jobs, as always, can only read.

- **Home card**: when a device is playing, Home shows a compact "now playing" row (cover, title,
  artist, play or pause, next), tinted with the average colour of the cover and darkened so white
  text stays readable. It reads through the background door and its buttons go through
  the interactive door, so the connector's permission applies to them too. It refreshes every 15
  seconds while Home is open. The page's CSP allows images only from its own origin, so core
  fetches covers for it, and only addresses of the exact form `https://i.scdn.co/image/<hex>`,
  so the endpoint cannot be used as a general proxy.

## Consequences
Each user spends five minutes once on the Spotify dashboard and needs Premium. If Spotify changes
the Development Mode rules again, only this connector is affected. A future playlist writing tool
must be a plain write, and should get its own approval in the UI even in Free mode, or the
connector should move to *Ask first* by default.
