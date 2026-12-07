# 0010: Connecting accounts from the app, credentials sealed on disk

Status: accepted.

## Context
The goal is that anyone can install Fungo alone: buy the hardware, run one command (or give
`INSTALL.md` to an agent), open the app. Asking people to edit `.env` for their mailbox, or to
create a Google Cloud or Spotify developer project, breaks that.

- A shared OAuth client shipped with Fungo does not work at scale. Gmail scopes are "restricted":
  an unverified client is capped at 100 users in total. Passing that cap needs Google's
  verification, and a yearly third party security assessment when data reaches other servers
  (the optional cloud model would count). Spotify's development mode allows 5 users per app, one
  app per developer, and the owner must have Premium (February 2026).
- Google Photos no longer lets apps read the user's library (March 2025).

## Decision
- **Open standards first, with app passwords:** IMAP/SMTP for mail, CalDAV (read and write) or a
  private iCal address (read only) for the calendar. The app has presets for Gmail, iCloud and
  Fastmail (servers, ports, where to create the app password) and an "Other" form. Outlook.com is
  not in the list: it no longer accepts app passwords.
- **Connected from the app**, in the wizard (with the setup token) and in Menu, Apps. Saving runs
  a connection test through the gatekeeper's read only endpoint (`check_connection`); if it fails,
  the previous login is kept and the user sees a plain explanation.
- **Storage:** `data/secrets/<account>/credentials.enc`, AES-GCM with a key derived (HKDF) from
  `SECRETS_KEY` in `.env` and the account name. Each connector container mounts only its own
  folder, read only, and reads the file on every call (no restart after a new login). The API
  never returns passwords or the secret iCal address. This is an exception to "secrets only in
  `.env`": `.env` keeps the master key, the app keeps what the user typed. The sealing protects
  copies of `data/` (backups, a disk taken elsewhere); it does not protect against someone who
  already has both `data/` and `.env`.
- Accounts are connected only from the app. The first versions also read `IMAP_HOST`, `ICS_URL`
  and similar variables from `.env`; that second path was removed before the first release.
- **Later, optional, "bring your own":** "Connect Google" (OAuth) and Spotify (done, ADR 0012), each with the user's
  own client created with a guide, never a client shared by the project.

## Consequences
The mail and calendar connectors always run; without an account they answer "not connected".
`make init` adds `SECRETS_KEY` to older `.env` files. The dev stack uses demo accounts
(`DEMO_ACCOUNTS=true`). The calendar connector is tested against a real CalDAV server (Radicale).
