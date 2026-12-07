# How it works

```
phone / laptop (PWA) --Tailscale HTTPS--> caddy --> core (API, agent, scheduler, proactive engine)
                                                      |-- sqush (GPU)          the local model
                                                      |-- embeddings, whisper  (CPU)
                                                      |-- ntfy                 push notifications
                                                      '-- gatekeeper           permissions, approvals, audit
                                                              '-- mcp-mail, calendar, notes, files,
                                                                  search (searxng), fetch, spotify
```

Every box is a container in `compose.yaml`. Only Caddy publishes a port.

## Services

| Service | What it does |
|---|---|
| `caddy` | HTTPS on the Tailscale address; serves the app and proxies `/api` to core |
| `core` | the API, the agent loop, memory, the scheduler and the proactive engine (Python, FastAPI) |
| `sqush` | the local model: Qwen4-35B-A3B on a patched llama.cpp ([Sqush](https://github.com/davidemodolo/Sqush)) |
| `embeddings` | Qwen3-Embedding-0.6B on the CPU, for memory search |
| `whisper` | faster-whisper on the CPU, for voice messages |
| `gatekeeper` | the only door to the apps ([Security](security.md#the-gatekeeper)) |
| `mcp-*` | one small MCP server per app ([ADR 0006](decisions/0006-connectors.md)) |
| `searxng` | self-hosted web search, no API key |
| `ntfy` | push notifications to the phone |

## The agent

A plain tool loop inside core rather than a framework ([ADR 0001](decisions/0001-orchestrator.md)):
the model gets the conversation, the memory files and the tools the gatekeeper exposes, and the
answer streams to the app. A router picks the local model and, if you allowed it, falls back to the
cloud for chat only ([ADR 0002](decisions/0002-model-router.md)).

## Memory

Plain Markdown you can edit: `PROFILE.md` (who you are), `INSTRUCTIONS.md` (how Fungo should
behave), `MEMORY.md` (facts it learned, one per line). They are indexed with embeddings for search.
Every night a **dreaming** pass rereads the day's conversations, keeps what is worth remembering
and writes a short diary entry in `DREAMS.md`.

## The proactive engine

Background jobs collect new mail, upcoming events and note changes every few minutes. The local
model reads them in batches, with no tools at all, and writes **cards**: what happened, why it
matters, and suggested next steps. Urgent cards can be pushed to the phone, within your quiet
hours and a daily limit. Your thumbs up or down on a card is summarized into preferences the engine
reads next time. A daily digest sums up the rest.

## The app

A PWA in plain JavaScript modules, no framework and no build step
([ADR 0003](decisions/0003-pwa-without-build-step.md)), styled in the spirit of Truffle
([ADR 0009](decisions/0009-visual-design.md)). Screens update by themselves: the server sends a
hint when something changes and the screen on display reloads its data
([ADR 0013](decisions/0013-live-updates.md)).
