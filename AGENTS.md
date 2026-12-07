# Fungo

Personal always-on assistant (an open source take on Truffle), running in Docker on this desktop
and used mainly from a phone or a laptop over Tailscale. The full plan is in `PLAN.md`: read it
before any work, follow it one phase at a time, and track progress in `STATUS.md`.

## Rules

- **English only.** Everything in the repo is in English: code, comments, docs, UI strings,
  commit messages, ADRs. The only exception is the assistant's runtime reply language, which is a
  setting (`ASSISTANT_LANGUAGE`).
- **No em dashes or en dashes**, anywhere (docs, comments, UI, commit messages). Use commas,
  colons, parentheses or separate sentences.
- **No AI attribution** in commits or pull requests: no `Co-Authored-By` trailers, no "Generated
  with" footers, no mention of an AI tool.
- Never commit or push unless the user asks in that moment.
- Stop at the end of each phase and ask the user for a review.
- Ask before sudo, host package installs, firewall changes, external accounts or bots, real
  credentials.
- Do not modify `~/Documents/Dev/Sqush` (read-only source, especially `patches/`).
- Verify OpenClaw or Hermes config keys in the official docs for the pinned version; never guess.
- Pin every image and dependency. Secrets only in `.env`; keep `.env.example` current.
- Record non-obvious choices as ADRs in `docs/decisions/`.
- Everything runs through docker compose; only `caddy` publishes a port, bound to the Tailscale IP.
