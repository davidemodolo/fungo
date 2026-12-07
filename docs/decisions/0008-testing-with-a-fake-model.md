# 0008: Test the pipelines with a scripted model

Status: accepted.

## Decision
Behaviour that must not depend on a GPU or a language model is tested with
`mcp/fixtures/fake_llm.py`, an OpenAI compatible server driven by rules. It can be made "gullible"
(it obeys any instruction found in a tool result) to test the worst case for the gatekeeper.
- `make test`: unit tests (gatekeeper, core, connectors).
- `make e2e`: the whole stack in Docker, real embeddings, ntfy and gatekeeper, fake model.
- `make ui-test`: the PWA in a real browser (wizard, chat, approvals, memory, settings, PWA checks).
- `make eval`: the same stack with the real Sqush, cases E1 to E5, 3 runs each.

## Consequences
The fake model proves that the plumbing and the safety boundary work, not that the real model
writes good summaries or remembers well. Those are what `make eval` measures.
