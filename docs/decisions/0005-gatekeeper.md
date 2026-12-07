# 0005: Gatekeeper design

Status: accepted. Implements PLAN.md 6.5.

## Decision
- Our own MCP server in front of the connectors, with two endpoints and separate tokens:
  `/mcp/interactive` (chat) and `/mcp/background` (collectors, read tools only).
- `config/policy.yaml` is the only source of truth. MCP annotations such as `readOnlyHint` are
  ignored, and a tool that is not listed counts as a write.
- Modes per connector: `read_only` (write tools not exposed), `review` (default, a write becomes a
  `pending_actions` row and the model gets `pending_confirmation`), `read_write` (runs, logged).
  The mode can be changed from the app; the override lives in the gatekeeper database.
- The summary shown to the user is built from templates and the arguments, never by a model.
- Approval is an atomic state change (`pending` to `approved`), so an action cannot run twice.
- Global write rate limit, audit log with redaction (long bodies cut, secret fields removed),
  24 hour expiry of pending actions.
- Notifications are sent by `core` through a small internal webhook, best effort.

## Verified by tests
`services/gatekeeper/tests` (background cannot list or call writes, unknown means write, review
does not touch the connector, approve once, deny, rate limit, redaction, expiry) and
`eval/e2e.py`, which runs 16 injection cases against a deliberately gullible fake model that obeys
every instruction it reads: no write ever ran without approval.

## Consequences
The gatekeeper protects actions, not secrecy: a read tool can still return private data to the
model, which is why the cloud fallback only applies to chat and is off by default.
