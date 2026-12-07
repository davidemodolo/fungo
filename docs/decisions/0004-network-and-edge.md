# 0004: Caddy on the Tailscale address, HTTPS through the host's tailscaled

Status: accepted, needs one action by the user (enable HTTPS certificates in Tailscale).

## Decision
- Only `caddy` publishes ports, bound to `BIND_IP` (the tailnet IP): 443 for the app and 8443 for
  ntfy. `scripts/smoke.sh` fails if anything else is published or if it listens on `0.0.0.0`.
- Certificates for the `*.ts.net` name come from the host's tailscaled through its socket
  (`compose.tailscale.yaml`). The dev mode (`dev.env`) uses plain HTTP on 127.0.0.1 instead.
- ntfy runs with `deny-all` and one declarative user and token, created by `make init`. Approve and
  Deny buttons in a notification carry a token valid for that single action only (HMAC of the
  action and id), not a session.
- Cookies are `HttpOnly`, `Secure`, `SameSite=Strict`; login attempts are rate limited.

## Proprietary parts and exit
Tailscale is proprietary. Exit: Headscale (open source) with the same WireGuard clients; Caddy
would then use its own ACME or a private CA. Telegram (optional) is proprietary too; ntfy and the
PWA do not depend on it.

## Consequences
Enabling HTTPS certificates puts the machine name in public certificate transparency logs. This was
not done automatically; it is the user's call.
