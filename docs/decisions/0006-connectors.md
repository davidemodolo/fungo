# 0006: Our own small MCP connectors

Status: accepted. PLAN.md 6.6 preferred maintained third party servers when they fit.

## Decision
`mcp/connectors/fungo_mcp` has one small FastMCP server per connector, all in one image:
- `notes`: reads the notes folder, writes only inside `Fungo/` (path checks, tested).
- `files`: read only, the volume is mounted `:ro` as well.
- `fetch`: downloads a page as text, resolves the host and blocks private, loopback, link local,
  reserved and Tailscale (100.64.0.0/10) addresses and single label Docker names, checked again on
  every redirect.
- `search`: SearXNG (self hosted, no API key).
- `mail`: IMAP and SMTP with an app password. `calendar`: reads a private ICS URL (no writes yet).
- Test fixtures: `fake_mail`, `fake_calendar`, `fake_web` with deterministic data.

## Why
The security properties we care about (folder confinement, SSRF, explicit tool lists) are easier to
guarantee in 100 lines we read than in a general server we configure. Tool names and arguments
match the policy file.

## Consequences
The mail and calendar connectors are written but not tested against a real account (credentials
are the user's to provide). The calendar has no event creation. Exit: replace any connector by a
community MCP server, adapting `config/policy.yaml`.
