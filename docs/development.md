# Development

## Everyday commands

| Command | What it does |
|---|---|
| `make up` / `make down` | start / stop |
| `make logs`, `make ps` | follow logs, service status |
| `make test` | unit tests of the services and connectors |
| `make lint` | ruff on all Python code |
| `make e2e` | full end to end test with a fake model (no GPU needed) |
| `make ui-test` | drives the app in a real browser, wizard included |
| `make screenshots` | retakes the screenshots from a fresh test stack |
| `make smoke` | health of every service and one real model call |
| `make eval` | quality evaluation on the real model (GPU needed) |
| `make dev-up` | local test mode: HTTP on 127.0.0.1:8088, fake model, mail and calendar |
| `make pc-up` / `make pc-down` | use Fungo on this computer only (HTTP on 127.0.0.1:8088), real model and real accounts |
| `make docs` / `make docs-serve` | build this site with the demo into `site/`, or build and serve it on 127.0.0.1:8000 |

Tests and the dev stack keep their data in `data/dev`, so they never touch your real data in
`data/`. `make e2e`, `make ui-test` and `make screenshots` reset the dev stack and stop a stack
started with `make pc-up`.

## Testing without a GPU

The pipelines are tested against a scripted fake model and fake mail, calendar and web
([ADR 0008](decisions/0008-testing-with-a-fake-model.md)). The fake model can be made "gullible",
obeying every instruction it reads, which is how the prompt injection corpus in `eval/injection/`
proves that the gatekeeper, not the model, stops unwanted writes. `make eval` runs the same cases
on the real model and records quality and timings in `eval/results/`.

## The demo

`demo/fungo-demo.js` stands in for the server: it answers the app's API calls in the browser from
made up data and plays the live update hints. `scripts/build_demo.py` copies the real app from
`services/web/public` next to it, so the demo is always the current app. Provider presets and
cloud models are read from the core sources at build time.

## Layout

| Path | What is there |
|---|---|
| `compose.yaml` | the services |
| `config/` | gatekeeper policy, Caddy, defaults |
| `services/core`, `services/gatekeeper`, `services/web`, `services/whisper` | our code |
| `mcp/connectors` | the MCP connectors; `mcp/fixtures` the fakes for tests |
| `eval/` | end to end, browser and quality tests |
| `demo/` | the demo's stand-in server |
| `docs/` | this site; `docs/decisions/` the ADRs |
| `PLAN.md`, `STATUS.md` | the original plan, and what is done and what is not |

## Contributing

- Everything in the repository is in English, without em or en dashes.
- Pin every image and dependency. Secrets only in `.env`.
- Record non-obvious choices as an ADR in `docs/decisions/`.
- Conventional commit messages.
