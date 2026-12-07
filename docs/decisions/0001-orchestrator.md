# 0001: Own agent loop instead of OpenClaw or Hermes

Status: accepted for now, open to revisit. This deviates from phase 0 of PLAN.md.

## Context
PLAN.md asked to install OpenClaw, then Hermes, run the evaluation cases E1 to E5 on both with the
real model, and pick one. That evaluation needs the GPU and the user's recordings, and the GPU was
not free while this was built (another container held 11 GB of VRAM, Sqush needs 18.6 GB just for
its weights). Both candidates also bring a large surface (their own memory, channels, scheduler,
plugin system, config keys that change between versions) that we would have to bend around three
requirements that matter most here: the permission gateway, untrusted content handling and the
single slot of Sqush.

## Decision
The chat agent is a small tool calling loop inside `core` (`services/core/fungo_core/agent.py`,
about 150 lines):
- OpenAI compatible chat with tools, streaming, up to 6 rounds.
- Tools are the gatekeeper's `/mcp/interactive` tools plus two local ones, `memory_save` and
  `memory_search`.
- Tool results are wrapped in `<tool_result untrusted="true">` and the system prompt states they
  are data.
- Memory is plain markdown on a volume, consolidated by a nightly job (`memory.py`, "dreaming").
- Telegram is a small long polling bridge (`telegram.py`), text only.

How it scores against the requirements of PLAN.md section 6.4: R1 yes (any OpenAI endpoint with
tools), R2 yes (official MCP SDK over streamable HTTP with a bearer token), R3 yes, R4 yes (nightly
pass, manual trigger in the app), R5 text only, untested without a bot token, R6 yes (it is our
API), R7 yes (APScheduler), R8 yes (two gatekeeper endpoints), R9 yes (compose plus yaml), R10 the
system prompt is short (about 1.6k characters plus profile and memory) plus the tool schemas, not
measured with a tokenizer yet, R11 not applicable, it is our code.

## Rejected
- OpenClaw, Hermes: not evaluated for the reasons above, not rejected on merit. The interface
  between `core` and the agent is one async generator (`Agent.chat`), so swapping it later means
  writing an adapter that talks to their API, with the gatekeeper still as the only tool source.
- LangChain or similar frameworks: more code and more churn than the loop they would replace.

## Consequences
- Less to maintain and everything configurable from the wizard, but we own the agent quality:
  no skills ecosystem, no voice or image channels beyond the PWA, no learned skills.
- Quality on the real model is unmeasured. `make eval` runs E1 to E5 and must be run once the GPU
  is free. If E2 (memory) or E1 (summaries) fail, revisit this ADR first.
- Exit: a Hermes or OpenClaw adapter behind `Agent.chat`.
