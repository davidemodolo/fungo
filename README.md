# Fungo

**An open source, local first personal assistant: your mail, calendar and memory, on your own GPU.**

A personal assistant that lives on your own computer, in the spirit of Truffle. It reads your mail
and calendar, remembers things about you, works in the background and taps you on the shoulder
when something matters. It talks to a local model ([Sqush](https://github.com/davidemodolo/Sqush),
a patched llama.cpp running Qwen4-35B-A3B on one RTX 3090) and, only if you add an
[OpenRouter](https://openrouter.ai) key, to a cloud model as a fallback. You use it from your phone or laptop over Tailscale, as an installable
web app.

Everything runs in Docker. Nothing is exposed to the internet.

<p align="center">
  <img src="docs/screenshots/home.png" width="24%" alt="Home: an email waiting for approval and cards about mail that needs a reply">
  <img src="docs/screenshots/chat.png" width="24%" alt="Chat: answers on the page, tool and model shown as small pills">
  <img src="docs/screenshots/memory.png" width="24%" alt="Memory: the last nightly dream and the editable memory files">
  <img src="docs/screenshots/wizard-welcome.png" width="24%" alt="First run wizard: system check and setup token">
</p>
<p align="center">
  <img src="docs/screenshots/desktop-home.png" width="72%" alt="Home on a laptop">
  <img src="docs/screenshots/home-dark.png" width="24%" alt="Home in dark mode">
</p>

The screenshots come from the test stack with demo data (`make screenshots`).

## What you get

- **Chat** with text, photos and voice messages. Each answer says if it ran locally or in the cloud.
- **Memory** you can read and edit (`PROFILE.md`, `INSTRUCTIONS.md`, `MEMORY.md`), plus a nightly
  "dreaming" pass that keeps what is worth remembering from your conversations.
- **Apps** through MCP: email, calendar, notes, files, web search, web pages, Spotify. Mail and calendar
  are connected from the app with an app password, no developer account needed.
- **Permissions**: every app is *read only*, *ask first* (default) or *free*. Anything that
  changes the outside world waits for your approval, on Home or in a push notification.
- **Proactive cards**: a background engine reads new mail, calendar and note changes and shows
  what deserves attention, with a reason. Your thumbs up or down teaches it.
- **First run wizard** in the app: password, language, profile, app permissions, notifications,
  optional OpenRouter key.

## How it is built

```
phone / laptop (PWA) --Tailscale HTTPS--> caddy --> core (API, agent, scheduler, proactive)
                                                      |-- sqush (GPU)  <- local model
                                                      |-- embeddings, whisper (CPU)
                                                      |-- ntfy (push notifications)
                                                      '-- gatekeeper (permissions, approvals, audit)
                                                              '-- mcp-mail, calendar, notes, files, search, fetch, spotify
```

The **gatekeeper** is the only door between the assistant and your apps. Background jobs get a
read only door. A tool it does not know counts as a write. Text from emails, web pages and files
is treated as data, never as instructions, and the proactive engine has no tools at all. See
`docs/decisions/` for the reasoning behind every choice.

## Install

Prerequisites: Docker with Compose, the NVIDIA Container Toolkit,
Tailscale, and the Sqush repo with its models downloaded.

```bash
make init          # creates .env with fresh secrets and detects your Tailscale name
# edit .env: check SQUSH_DIR, optionally NOTES_DIR and FILES_DIR
make up            # builds and starts everything (the first build compiles llama.cpp, about 10 minutes)
```

Then open the address printed by `make init` (`https://<this machine>.<tailnet>.ts.net`) from any
device on your tailnet and follow the wizard. It asks for the setup token that `make init` printed
(also in `.env` as `SETUP_TOKEN`).

### Tailscale HTTPS

The app needs HTTPS (camera, microphone, installable PWA). In the Tailscale admin console enable
**MagicDNS** and **HTTPS Certificates** for your tailnet. Caddy then gets the certificate of
`*.ts.net` name from the host's Tailscale (`compose.tailscale.yaml` mounts its socket). Enabling it
publishes the machine name in public certificate transparency logs, so read the Tailscale page
before you switch it on, and give the machine a neutral name first (*Machines, Edit machine name*
in the admin console). After a rename run `make init` again: it picks up the new name.

### The GPU must be free

Sqush at the full 262k context needs about 22.8 GB of VRAM. If another program holds GPU memory
the model will not load. Lower `SQUSH_CTX` in `.env` (for example 65536) to fit, or free the GPU.
To use a Sqush that already runs on the host, remove `COMPOSE_PROFILES=local` from `.env` and set
`SQUSH_URL=http://host.docker.internal:8080`.

### Phone notifications

Install the **ntfy** app, add the server and credentials shown in *Menu, Settings* (or at the end
of the wizard) and subscribe to the topic. Approval requests arrive with Approve and Deny buttons.

### Cloud model (optional)

Fungo works fully offline. If you want a cloud model too, for when the local one is busy or for a
harder question, create a key at [openrouter.ai/keys](https://openrouter.ai/keys), add some credit
and paste the key in the wizard or in *Menu, Settings*. One key gives you models from Anthropic,
OpenAI, Google and others; the default is `anthropic/claude-haiku-5.5` (cheap and good), and
`qwen/qwen4-35b-a3b` is the same model as the local one for a few cents. Fungo checks the key and
the model before saving them.

Only chat messages can go to the cloud, and only when the fallback is on or you pick *Cloud* in a
conversation; reading your mail, memory and cards never does. Cloud chats pass through OpenRouter
and the model's provider: in OpenRouter's privacy settings you can allow only providers that do
not train on or keep your prompts. See ADR 0011.

### Mail and calendar

Connect them in the wizard or later in *Menu, Apps*. Fungo signs in with an **app password**, a
separate password you can revoke at any time: there are presets for Gmail, iCloud and Fastmail,
and an "Other" form for any IMAP/SMTP and CalDAV provider. With CalDAV (iCloud, Fastmail,
Nextcloud...) Fungo can also create events; Gmail's calendar is read only through its secret iCal
address. The passwords are sealed on disk (ADR 0010) and never shown again.

### Spotify (optional)

Fungo can tell you what is playing, search, and play, pause or skip music on your phone, computer
or speakers. Spotify does not let an open source project share one key, so you create your own
app once: *Menu, Apps, Spotify* shows the steps and the Redirect URI to paste. You need Spotify
Premium, and your app works for up to 5 Spotify accounts that you add in its User Management.
Playback controls run without approval; you can change that in *Menu, Apps*. See ADR 0012.

## Everyday commands

| Command | What it does |
|---|---|
| `make up` / `make down` | start / stop |
| `make logs`, `make ps` | follow logs, service status |
| `make test` | unit tests of the services and connectors |
| `make e2e` | full end to end test with a fake model (no GPU needed) |
| `make ui-test` | drives the app in a real browser, wizard included |
| `make screenshots` | retakes the README screenshots from a fresh test stack |
| `make smoke` | health of every service and one real model call |
| `make eval` | quality evaluation E1 to E5 on the real model (GPU needed) |
| `scripts/backup.sh` | encrypted backup with restic, see the script header |
| `make dev-up` | local test mode: HTTP on 127.0.0.1:8088, fake mail and calendar |
| `make pc-up` / `make pc-down` | use Fungo on this computer only (HTTP on 127.0.0.1:8088), real model and your real accounts, no Tailscale needed |

Tests and the dev stack keep their data in `data/dev`, so they never touch your real data in `data/`.

## Layout

`compose.yaml` services, `config/` policy and defaults, `services/` our code (`gatekeeper`, `core`,
`web`, `whisper`), `mcp/` connectors and test fixtures, `eval/` end to end and quality tests,
`docs/decisions/` ADRs, `docs/user/` guide, `PLAN.md` the original plan, `STATUS.md` what is done
and what is not.

## Inspired by Truffle

Fungo is openly inspired by [Truffle](https://truffle.net): the idea of an always on assistant
that runs on hardware you own, and the calm look of its app (soft fog background, floating cards,
one dock at the bottom). Fungo is an independent open source project, not affiliated with or
endorsed by Truffle. Only the general style was used as a reference: no Truffle code, assets,
fonts, names or copy are in this repository (see `docs/decisions/0009-visual-design.md`).

## License

[MIT](LICENSE). The Figtree font in `services/web/public/fonts/` is under the SIL Open Font
License 1.1 (`OFL.txt`).
