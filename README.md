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

**[Documentation](https://davidemodolo.github.io/fungo/)** · **[Live demo](https://davidemodolo.github.io/fungo/demo/)**
(the real app in your browser, with made up data)

## What you get

- **Chat** with text, photos and voice messages, answered locally or, if you allow it, in the cloud.
- **Memory** you can read and edit, plus a nightly "dreaming" pass that keeps what matters.
- **Apps** through MCP: email, calendar, notes, files, web search, web pages, Spotify.
- **Permissions**: every app is *read only*, *ask first* (default) or *free*; changes to the
  outside world wait for your approval, on Home or in a push notification.
- **Proactive cards** about new mail, events and notes, with a reason, that learn from your feedback.

## Quick start

Prerequisites: Docker with Compose, the NVIDIA Container Toolkit, Tailscale, and the
[Sqush](https://github.com/davidemodolo/Sqush) repo with its models downloaded.

```bash
make init          # creates .env with fresh secrets and detects your Tailscale name
make up            # builds and starts everything
```

Then open the address `make init` printed and follow the wizard. The
[install guide](https://davidemodolo.github.io/fungo/install/) covers Tailscale HTTPS, a shared
GPU, notifications and the optional cloud model; `make pc-up` tries it on this computer only.

## Learn more

- [How it works](https://davidemodolo.github.io/fungo/architecture/) and
  [Security and privacy](https://davidemodolo.github.io/fungo/security/): the gatekeeper is the
  only door between the assistant and your apps, and the model is never trusted with it.
- [Apps and accounts](https://davidemodolo.github.io/fungo/apps/), the
  [user guide](docs/user/guide.md) and the [decisions](docs/decisions/) behind every choice.
- [Development](https://davidemodolo.github.io/fungo/development/): tests with a fake model, the
  demo, the layout of the repository. `STATUS.md` says what is done and what is not.

## Inspired by Truffle

Fungo is openly inspired by [Truffle](https://truffle.net): the idea of an always on assistant
that runs on hardware you own, and the calm look of its app (soft fog background, floating cards,
one dock at the bottom). Fungo is an independent open source project, not affiliated with or
endorsed by Truffle. Only the general style was used as a reference: no Truffle code, assets,
fonts, names or copy are in this repository (see `docs/decisions/0009-visual-design.md`).

## License

[MIT](LICENSE). The Figtree font in `services/web/public/fonts/` is under the SIL Open Font
License 1.1 (`OFL.txt`).
