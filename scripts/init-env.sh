#!/usr/bin/env bash
# Creates .env from .env.example, fills every secret and detects the Tailscale settings.
# Safe to run again: it only fills values that are still empty.
set -euo pipefail
cd "$(dirname "$0")/.."

[[ -f .env ]] || { cp .env.example .env; chmod 600 .env; echo "created .env"; }
chmod 600 .env

get() { grep -E "^$1=" .env | head -1 | cut -d= -f2- | sed 's/[[:space:]]*#.*$//'; }
set_var() { # set_var KEY VALUE  (only when currently empty)
  local cur; cur="$(get "$1")"
  if [[ -z "$cur" ]]; then
    local esc; esc="$(printf '%s' "$2" | sed -e 's/[\/&|]/\\&/g')"
    sed -i "s|^$1=.*|$1='$esc'|" .env
    echo "set $1"
  fi
}
rand() { openssl rand -hex "${1:-24}"; }

# Data folders must belong to the host user, or Docker would create them as root.
mkdir -p data/{core,gatekeeper,ntfy,caddy,notes,files,models-embed,models-whisper,secrets/mail,secrets/calendar,secrets/spotify}
for kv in FUNGO_UID:"$(id -u)" FUNGO_GID:"$(id -g)"; do
  k="${kv%%:*}"; v="${kv#*:}"
  grep -q "^$k=" .env || echo "$k=$v" >> .env
  sed -i "s|^$k=.*|$k=$v|" .env
done

sq="$(get SQUSH_DIR)"
if [[ "$sq" == *CHANGE_ME* ]]; then
  guess="$HOME/Documents/Dev/Sqush"
  [[ -d "$guess/models" ]] && sed -i "s|^SQUSH_DIR=.*|SQUSH_DIR=$guess|" .env && echo "set SQUSH_DIR=$guess"
fi

# Key that seals the account credentials saved from the app (ADR 0010). Added to older .env files.
grep -q "^SECRETS_KEY=" .env || echo "SECRETS_KEY=" >> .env
set_var SECRETS_KEY "$(rand 32)"

for k in SETUP_TOKEN INTERNAL_TOKEN GATEKEEPER_TOKEN_INTERACTIVE GATEKEEPER_TOKEN_BACKGROUND \
         GATEKEEPER_TOKEN_ADMIN SEARXNG_SECRET; do set_var "$k" "$(rand 24)"; done

# ntfy: one user, one token, access to the topic. Declarative, see ntfy "pre-provisioned" auth.
if [[ -z "$(get NTFY_PASSWORD)" ]]; then
  pw="$(rand 12)"; tok="tk_$(openssl rand -hex 15 | cut -c1-29)"
  hash="$(printf '%s\n%s\n' "$pw" "$pw" | docker run --rm -i --entrypoint ntfy \
          binwiederhier/ntfy:v2.15.0 user hash 2>/dev/null | tail -1)"
  [[ -n "$hash" ]] || { echo "could not hash the ntfy password (is docker running?)" >&2; exit 1; }
  user="$(get NTFY_USER)"; topic="$(get NTFY_TOPIC)"
  set_var NTFY_PASSWORD "$pw"
  set_var NTFY_TOKEN "$tok"
  set_var NTFY_AUTH_USERS "$user:$hash:user"
  set_var NTFY_AUTH_TOKENS "$user:$tok:fungo-core"
  set_var NTFY_AUTH_ACCESS "$user:$topic:rw"
fi

# Tailscale address and name (needs tailscale on the host; skip silently otherwise). They are set
# when empty, and updated when the machine was renamed in Tailscale (the stored name is a
# *.ts.net name that is no longer this machine's).
if command -v tailscale >/dev/null; then
  ip="$(tailscale ip -4 2>/dev/null | head -1 || true)"
  name="$(tailscale status --json 2>/dev/null | python3 -c 'import sys,json;print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))' 2>/dev/null || true)"
  old="$(get CADDY_SITE_ADDRESS | tr -d "'")"
  if [[ -n "$ip" && -n "$name" && "$old" == *.ts.net && "$old" != "$name" ]]; then
    for k in BIND_IP CADDY_SITE_ADDRESS PUBLIC_URL CADDY_NTFY_SITE_ADDRESS NTFY_PUBLIC_URL; do
      sed -i "s|^$k=.*|$k=|" .env
    done
    echo "Tailscale name changed: $old -> $name"
  fi
  if [[ -z "$(get BIND_IP)" && -n "$ip" && -n "$name" ]]; then
    set_var BIND_IP "$ip"
    set_var CADDY_SITE_ADDRESS "$name"
    set_var PUBLIC_URL "https://$name"
    set_var CADDY_NTFY_SITE_ADDRESS "$name:8443"
    set_var NTFY_PUBLIC_URL "https://$name:8443"
  fi
fi

echo
echo "Setup token (asked by the first run wizard): $(get SETUP_TOKEN | tr -d "'")"
echo "Next: make up, then open $(get PUBLIC_URL | tr -d "'") and follow the wizard."
