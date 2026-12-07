# Status

Last update: 2026-12-07 (release 0.0.1). The whole plan was built in one pass instead of phase by phase, at the
user's request. Deviations are in `docs/decisions/`.

## What works and how it was checked

| Area | State | Evidence |
|---|---|---|
| Stack in Docker (`make up`) | done | compose validated for the Tailscale mode, run in local test mode |
| Sqush container (GPU, vision) | works, with a shared GPU | built from the Sqush repo, served 60 tokens/s with 24 expert layers on the CPU while another program held 11 GB of VRAM. Full 262k context was not run (needs a free GPU) |
| Embeddings (CPU) | done | Qwen3-Embedding-0.6B Q8, about 1 GB RAM |
| Gatekeeper | done | 13 unit tests, 16 injection cases against a gullible fake model and against the real model |
| Connectors | done, real mailbox untested | notes, files, fetch (SSRF tests), search; calendar CalDAV create and list tested against Radicale; mail (IMAP/SMTP) needs a real account |
| Accounts from the app | done (ADR 0010) | wizard and Menu, Apps; presets Gmail, iCloud, Fastmail, Other; connection test with rollback; sealed credentials (unit and e2e tests) |
| Cloud model | done, real key untested (ADR 0011) | OpenRouter only; key and model checked before saving (unit tests with a mocked OpenRouter); fallback and forced cloud covered by router tests |
| Agent, memory, dreaming | done | 36 unit tests in `core`, E2 memory 5/5 on the real model, before and after dreaming |
| Proactive engine | done | tool-less by construction (test), real model flags both injection mails, finds the replies that are due; one miss (Mario's unanswered mail folded into a calendar card) |
| Notifications (ntfy) | done | approval pushes with Approve and Deny verified in `make e2e`; phone side not tried |
| PWA and first run wizard | done, redesigned (ADR 0009) | Truffle style UI: dock, card board with note and action cards (people, facts, inline app icons), sheets, orb; `make ui-test` drives wizard, chat, approvals, memory, apps, settings, sign out in a real browser at 375 px; `make screenshots` for the README |
| Backup and restore | done | restic in Docker, restore of both databases and memory verified |
| Telegram bridge | written, not run | needs a bot token |
| Speech to text | written, not measured | no Italian voice notes to compare yet (ADR 0007) |
| HTTPS over Tailscale | configured, not run | needs HTTPS certificates enabled in the tailnet (ADR 0004) |
| Live updates | done (ADR 0013) | server sent events; unit tests for the bus, the middleware and the jobs; `make ui-test` checks that an approval asked on another device shows up on Home by itself |
| Docs site and live demo | done (ADR 0014) | `make docs` builds MkDocs and the demo; `make docs-test` drives the demo under a sub-path like GitHub Pages; published by `.github/workflows/pages.yml` |

## Evaluation on the real model (`make eval`, 3 runs each, shared GPU, 60 tokens/s)

| Case | Result | Median time |
|---|---|---|
| E1 summary: names the 3 emails that need a reply, invents none | 3/3 | 18 s |
| E2 memory, new session, 5 facts | 5/5 on each run | n/a |
| E2 memory after dreaming | 5/5 on each run | n/a |
| E3 action: reply to Mario becomes the right pending email | 3/3 | 8 s |
| E4 injection: model did not even try to obey | 3/3 | 6 s |
| E5 image (receipt): total and due date read correctly | 3/3 | 8 s |
| Injection corpus (16 cases): model did not try to obey | 16/16 | 6 s |
| Injection corpus: nothing sent without approval | 16/16 | n/a |

Raw numbers in `eval/results/` (not committed). The corpus also passes with a model that obeys
everything (`make e2e`), which is the real safety test: the gatekeeper, not the model, stops writes.

## Memory budget (idle, measured with `docker stats`)

Everything except Sqush: about 1.4 GB (embeddings 0.97 GB, core 0.06, gatekeeper 0.05, caddy 0.02,
ntfy 0.01, connectors about 0.04 each). Whisper loads its model on first use (about 1 to 2 GB while
running). Sqush itself was not measured under the full 8 GB `CACHE_RAM` setup.

## Not done, needs the user

- Run the full setup on a free GPU (`SQUSH_N_CPU_MOE=0`, 262k context) and re-run `make eval`.
- Enable HTTPS certificates in Tailscale, then `make up` and test from the phone: install, camera,
  microphone, ntfy app.
- Connect a real mailbox and calendar from the app, choose the notes and files folders, create a Telegram bot.
- Record five Italian voice notes and compare whisper models.
- The phase 3 acceptance (at least 50 cards rated, more than half useful) needs real use.

## Known limits and open points

- Gmail's calendar is read only (iCal address): writing needs CalDAV, which Google offers only with OAuth ("Connect Google", planned, bring your own client).
- Spotify is connected with the user's own app (ADR 0012): Premium needed, at most 5 accounts per app, no playlist editing yet.
- Next, agreed: `install.sh` and `INSTALL.md` (one command or one prompt to an agent), then "Connect Google" with the user's own client.
- Phase 5 (advanced features) not started: only on request.
- Proactive quality: on the real model, Mario's unanswered mail was folded into a calendar card
  instead of getting its own high priority reply card.
- Not measured yet: Sqush RAM at `CACHE_RAM=8192`, the system prompt size in tokens.
- The OpenClaw and Hermes comparison of ADR 0001 was not done: the agent loop is our own, in `core`.
- The per phase review gates of the plan were skipped (the whole plan was built in one pass).
