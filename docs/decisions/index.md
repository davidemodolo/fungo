# Decisions

Architecture decision records: why Fungo is built the way it is, including the choices that
deviate from the original plan (`PLAN.md`) and what it would take to change them.

| ADR | Decision |
|---|---|
| [0001](0001-orchestrator.md) | Own agent loop instead of OpenClaw or Hermes |
| [0002](0002-model-router.md) | Model router inside core instead of a LiteLLM proxy |
| [0003](0003-pwa-without-build-step.md) | PWA in plain JavaScript modules, no framework, no build |
| [0004](0004-network-and-edge.md) | Caddy on the Tailscale address, HTTPS through the host's tailscaled |
| [0005](0005-gatekeeper.md) | Gatekeeper design |
| [0006](0006-connectors.md) | Our own small MCP connectors |
| [0007](0007-embeddings-and-speech.md) | Embeddings and speech to text |
| [0008](0008-testing-with-a-fake-model.md) | Test the pipelines with a scripted model |
| [0009](0009-visual-design.md) | Visual design in the spirit of Truffle |
| [0010](0010-accounts-and-credentials.md) | Connecting accounts from the app, credentials sealed on disk |
| [0011](0011-openrouter-only.md) | OpenRouter as the only cloud provider |
| [0012](0012-spotify.md) | Spotify with the user's own app |
| [0013](0013-live-updates.md) | Screens update by themselves (server sent events) |
| [0014](0014-docs-and-demo.md) | Documentation site and live demo on GitHub Pages |
