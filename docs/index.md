# Fungo

**An open source, local first personal assistant: your mail, calendar and memory, on your own GPU.**

Fungo lives on your own computer. It reads your mail and calendar, remembers things about you,
works in the background and taps you on the shoulder when something matters. It talks to a local
model ([Sqush](https://github.com/davidemodolo/Sqush), a patched llama.cpp running Qwen4-35B-A3B on
one RTX 3090) and, only if you add an [OpenRouter](https://openrouter.ai) key, to a cloud model as
a fallback. You use it from your phone or laptop over Tailscale, as an installable web app.
Everything runs in Docker and nothing is exposed to the internet.

[Try the demo](demo/){ .md-button .md-button--primary } [Install](install.md){ .md-button }

!!! warning "Alpha"
    Version 0.0.1 is the first public release: it works, but expect rough edges, and read
    [Security and privacy](security.md) before you connect your real accounts.

![Home: an email waiting for approval and cards about mail that needs a reply](screenshots/home.png){ width="24%" }
![Chat: answers on the page, tool and model shown as small pills](screenshots/chat.png){ width="24%" }
![Memory: the last nightly dream and the editable memory files](screenshots/memory.png){ width="24%" }
![First run wizard: system check and setup token](screenshots/wizard-welcome.png){ width="24%" }

## What you get

- **Chat** with text, photos and voice messages. Each answer says if it ran locally or in the cloud.
- **Memory** you can read and edit (`PROFILE.md`, `INSTRUCTIONS.md`, `MEMORY.md`), plus a nightly
  "dreaming" pass that keeps what is worth remembering from your conversations.
- **Apps** through MCP: email, calendar, notes, files, web search, web pages, Spotify. Mail and
  calendar are connected from the app with an app password, no developer account needed.
- **Permissions**: every app is *read only*, *ask first* (default) or *free*. Anything that changes
  the outside world waits for your approval, on Home or in a push notification.
- **Proactive cards**: a background engine reads new mail, calendar and note changes and shows what
  deserves attention, with a reason. Your thumbs up or down teaches it.
- **Live screens**: new cards, approvals and changes made on another device appear by themselves.

## Where to go next

- [Try the demo](try.md): the real app in your browser, with made up data.
- [Install](install.md) it on a computer with an NVIDIA GPU.
- [Using Fungo](user/guide.md): the everyday guide.
- [How it works](architecture.md) and the [decisions](decisions/index.md) behind it.

## Inspired by Truffle

Fungo is openly inspired by [Truffle](https://truffle.net): an always on assistant that runs on
hardware you own, with a calm app (soft fog background, floating cards, one dock at the bottom).
Fungo is an independent open source project, not affiliated with or endorsed by Truffle. No Truffle
code, assets, fonts, names or copy are used ([ADR 0009](decisions/0009-visual-design.md)).
