# Apps and accounts

Fungo reaches your data through small connectors (MCP servers), each in its own container and each
behind the [gatekeeper](security.md#the-gatekeeper). Connect accounts in the wizard or later in
*Menu, Apps*.

| App | What Fungo can do | Default permission |
|---|---|---|
| Email | search, read, send, move to a folder | Ask first |
| Calendar | list events; create events with CalDAV | Ask first |
| Notes | list, read, search, write Markdown notes in a folder | Ask first |
| Files | list, read and search a folder, read only | Read only |
| Web search | search through a self-hosted SearXNG | Free (it only reads the public web) |
| Web pages | open a page and read its text | Free (it only reads the public web) |
| Spotify | what is playing, search, play, pause, skip | Free |

## Permissions

Every app is *Read only* (Fungo can look but never change anything), *Ask first* (changes wait for
your approval) or *Free* (changes run right away, and are still logged). Change them in *Menu,
Apps*. A change waiting for approval shows on Home, in the chat under the answer that prepared it,
and in a push notification with Approve and Deny buttons.

## Mail and calendar

Fungo signs in with an **app password**: a separate password you can revoke at any time, without
giving away your real one. There are presets for Gmail, iCloud and Fastmail, and an *Other* form
for any IMAP/SMTP and CalDAV provider.

- With CalDAV (iCloud, Fastmail, Nextcloud...) Fungo can also create events.
- Gmail's calendar is read only, through its secret iCal address: Google offers no app password
  for calendars.
- Before saving, Fungo tests the connection; a failed test changes nothing. The passwords are
  sealed on disk and never shown again ([ADR 0010](decisions/0010-accounts-and-credentials.md)).

## Notes and files

Point `NOTES_DIR` and `FILES_DIR` in `.env` at your folders (for example an Obsidian vault and your
documents), then `make up`. Files are mounted read only; notes can be written, with approval.

## Spotify (optional)

Fungo can tell you what is playing, search, and play, pause or skip music on your phone, computer
or speakers; Home shows what is playing with play and skip buttons. Spotify does not let an open
source project share one key, so you create your own app once: *Menu, Apps, Spotify* shows the
steps and the Redirect URI to paste. You need Spotify Premium, and your app works for up to 5
Spotify accounts that you add in its User Management. Playback controls run without approval; you
can change that in *Menu, Apps* ([ADR 0012](decisions/0012-spotify.md)).

## Telegram (optional)

Create a bot with @BotFather, put its token in `TELEGRAM_BOT_TOKEN` and your own numeric Telegram
id in `TELEGRAM_ALLOWED_USER_ID` (`.env`), then `make up`. Only that id gets answers. Text only.
