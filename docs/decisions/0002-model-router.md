# 0002: Model router inside core instead of a LiteLLM proxy

Status: accepted. Deviates from PLAN.md 6.3.

## Context
PLAN.md used a LiteLLM proxy with the logical models `local`, `cloud`, `chat`, `background`,
`embed`. The wizard and the Settings page must change the cloud provider, model and key at runtime.
LiteLLM changes models at runtime only with its Postgres backed model store, and a config file
change needs a restart, which `core` cannot do without access to the Docker socket.

## Decision
`services/core/fungo_core/llm.py` implements the same logical names in about 150 lines:
- `local` and `background`: Sqush only. `background` never falls back, so private data in jobs
  stays local.
- `cloud`: the provider configured in Settings, only when enabled and a key is stored.
- `chat`: local first, cloud second when fallback is on (error or timeout, only before the first
  token is produced), or forced per conversation (`force=local|cloud`).
- `embed`: the CPU embeddings server.
- Every call writes `llm_log(logical, target, ok, ms, purpose)`, never content, so the app can
  show where an answer came from.
- Providers are any OpenAI compatible endpoint; presets for Anthropic, OpenAI, OpenRouter.
- The API key is stored in the core SQLite database and masked in every API answer.

## Rejected
- LiteLLM with Postgres: one more database and about 0.5 GB of RAM for features we do not use.
- A restart helper with the Docker socket: gives a web facing service control of the host.

## Consequences
Fewer providers than LiteLLM supports out of the box (native Anthropic format is not used, the
OpenAI compatible endpoint is). Exit: point `SQUSH_URL` and the cloud base URL at a LiteLLM proxy;
the router already speaks the OpenAI API.
