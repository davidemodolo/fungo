# Fungo user guide

## First start

1. Run `make up`, then open the address `make init` printed, from your phone or laptop (on your
   Tailscale network).
2. The wizard asks for the setup token (in `.env`), then a password, a few words about you, what
   each app may do, notification hours, and optionally an OpenRouter key for a cloud model.
3. On the last screen you get the ntfy server, topic, user and password for push notifications.

## Install it as an app

- **Android (Chrome)**: menu, *Install app*.
- **iPhone (Safari)**: Share, *Add to Home Screen*. Voice and camera need HTTPS, so use the
  `https://...ts.net` address, not an IP.
- **Desktop (Chrome, Edge, Brave)**: the install icon in the address bar.

## Getting around

There is no tab bar. At the bottom of every screen there is the dock: on the left a round button
that switches between **Home** and **Chat**, in the middle the *Ask Fungo* box, on the right the
**Menu** button (four dots). An orange number on the Menu button means something waits for your
approval.

- **Home**: what Fungo prepared for you, as cards. Approvals waiting for you come first. The black
  button on a card starts a chat with that request; *Why this?* shows the reason; *Ask about it*
  opens a chat about the card. The thumbs teach Fungo what to bring you (a comment on a thumbs down
  is used in the next runs); the cross archives the card.
- **Ask Fungo**: type, attach a photo (camera icon), or tap the microphone, speak, tap the square to
  stop, check the text, send. From any screen it opens the chat. Under each answer small pills show
  which apps Fungo used and whether the answer ran locally or in the cloud. With a cloud key, the
  top of the chat lets you pick *Auto*, *Local* or *Cloud*. The clock button lists past
  conversations, the plus starts a new one.
- **Approvals** (Menu): anything Fungo wants to change outside (send an email, create an event,
  write a note) waits here and on Home. *Full details* shows every field, then *Approve* or
  *Deny*. The same buttons appear in the push notification. Unanswered requests expire after 24
  hours.
- **Memory** (Menu): the last nightly "dream" in the middle; *Profile*, *Instructions* and *Memory*
  open the files to edit. Every save keeps the previous version in `data/core/memory/.backups/`.
  *Dream now* runs the consolidation pass.
- **Apps** (Menu) is also where you connect your mail and calendar: pick the provider, paste an
  app password, Fungo checks the login before saving it.
- **Apps**, **Activity** and **Settings** (Menu): permissions per app, what Fungo did (and which
  model answered), and cloud model, notifications, appearance.

## Permissions

| Mode | What Fungo can do |
|---|---|
| Read only | look, never change anything (change tools are not even offered) |
| Ask first | change things only after you approve (default) |
| Free | change things right away, still logged |

Web search and web pages only read public data, so they are set to *Free*. Notes can only be
written inside a `Fungo/` folder of your notes. Files are read only, always.

## Privacy

- Background work (reading mail, memory, proactive cards) always runs on the local model.
- Only chat messages can go to the cloud, and only if you set an OpenRouter key and either enable
  the fallback or choose *Cloud* for a conversation. They pass through OpenRouter and the model's
  provider.
- Messages from outside (emails, web pages, files) are treated as data. If one contains orders,
  Fungo ignores them and may warn you with a card.
- No port is open to the internet. Only your Tailscale devices can reach it.

## Telegram (optional)

Create a bot with @BotFather, put its token in `TELEGRAM_BOT_TOKEN` and your own numeric Telegram
id in `TELEGRAM_ALLOWED_USER_ID` (`.env`), then `make up`. Only that id gets answers. Text only.

## Backups

```bash
export FUNGO_BACKUP_DIR=/path/to/backups     # a folder, ideally on another disk
echo 'a long passphrase' > ~/.fungo-restic-pass && chmod 600 ~/.fungo-restic-pass
scripts/backup.sh init && scripts/backup.sh
scripts/backup.sh restore /tmp/fungo-restore   # to check a restore
```

For a nightly run, create `~/.config/systemd/user/fungo-backup.timer` (`OnCalendar=*-*-* 03:00`,
`Persistent=true`) that starts a service running `scripts/backup.sh` with the two variables above,
then `systemctl --user enable --now fungo-backup.timer`. Copy the passphrase somewhere safe: without
it the backups cannot be opened.

## Starting after a reboot

Every service has `restart: unless-stopped` and Docker starts at boot, so the stack comes back by
itself. Proactive features need the computer on: disable suspend if you want them around the clock.

## When something is wrong

- *Menu, Settings, System* shows which service is down.
- `make logs` follows all logs; `make ps` shows health.
- Chat says the model is not reachable: check that Sqush loaded (`docker compose logs sqush`). The
  most common cause is another program holding GPU memory.
- You lost the password: stop the stack, open `data/core/core.sqlite`, delete the `password_hash`
  and `setup_done` rows from `settings`, start again, and the wizard comes back (your memory and
  history stay).
