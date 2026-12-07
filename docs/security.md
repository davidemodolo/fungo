# Security and privacy

Fungo reads your mail, calendar and notes, so its design starts from one assumption: **the model
can be fooled**. An email or a web page can contain instructions, and a model may follow them. So
the model is never what stands between your data and the outside world.

## The gatekeeper

Every tool call goes through the gatekeeper, a small service that is the only door between the
assistant and your apps ([ADR 0005](decisions/0005-gatekeeper.md)).

- `config/policy.yaml` says which tools only read. Anything else, including a tool the gatekeeper
  has never seen, counts as a change.
- A change from an app set to *Ask first* does not run: it becomes a pending action with a summary
  built from its arguments (never written by the model), which you approve or deny. Approval is
  atomic, so an action cannot run twice; pending actions expire after 24 hours.
- Background work (the collectors, the proactive engine) gets a separate door that can only read.
- Changes have an hourly limit, and everything is written to an audit log (*Menu, Activity*), with
  long bodies cut and secrets removed.

`make e2e` runs 16 prompt injection cases against a fake model built to obey every instruction it
reads: nothing was ever sent without approval.

## Text from outside is data

Emails, web pages and files reach the model wrapped and marked as untrusted. The proactive engine,
which reads your new mail on its own, has no tools at all: it can only write cards. A message that
tries to give orders becomes a "suspicious message" card.

## Where your data lives

- Everything is in `data/` on your computer: databases, memory files, notes you let Fungo write.
- Account passwords and tokens are sealed with AES-GCM under a key derived from `SECRETS_KEY` in
  `.env`; each connector can read only its own account
  ([ADR 0010](decisions/0010-accounts-and-credentials.md)). This protects copies of `data/`, such as
  backups; it does not protect against someone who has both `data/` and `.env`.
- Backups (`scripts/backup.sh`) are encrypted with restic.

## Network

Only Caddy publishes a port, bound to the Tailscale address: nothing is reachable from the
internet ([ADR 0004](decisions/0004-network-and-edge.md)). The session cookie is `HttpOnly`,
`Secure` and `SameSite=Strict`, sign in attempts are rate limited, and the buttons in a push
notification carry a token valid for that one action only.

## What can reach the cloud

Nothing, unless you add an OpenRouter key. With a key, only chat messages can go to the cloud, and
only when the fallback is on or you pick *Cloud* in a conversation. Background work (reading your
mail, memory, cards) always stays local. Cloud chats pass through OpenRouter and the model's
provider: in OpenRouter's privacy settings you can allow only providers that do not train on or
keep your prompts ([ADR 0011](decisions/0011-openrouter-only.md)).

## Proprietary parts

Tailscale (exit: Headscale), OpenRouter (optional), Spotify (optional) and Telegram (optional).
The rest is open source.
