#!/usr/bin/env bash
# Checks every service through docker compose and runs one chat completion against the model.
set -uo pipefail
cd "$(dirname "$0")/.."
fail=0
# DEV=1 checks the local test stack (dev.env), PC=1 the one started by make pc-up.
DC=(docker compose)
[[ -z "${DEV:-}" ]] || DC=(docker compose --env-file .env --env-file dev.env)
[[ -z "${PC:-}" ]] || DC=(docker compose --env-file .env --env-file pc.env)
ok() { printf '  ok    %s\n' "$1"; }
bad() { printf '  FAIL  %s\n' "$1"; fail=1; }

echo "Service health:"
while read -r name state health; do
  if [[ "$state" == "running" && ( "$health" == "healthy" || -z "$health" ) ]]; then ok "$name"; else bad "$name ($state $health)"; fi
done < <("${DC[@]}" ps --format '{{.Service}} {{.State}} {{.Health}}')

echo "Published ports (only caddy may publish):"
ports="$(docker ps --filter label=com.docker.compose.project=fungo \
  --format '{{.Label "com.docker.compose.service"}} {{.Ports}}')"
published="$(awk '$0 ~ /->/ {print $1}' <<<"$ports" | sort -u | tr '\n' ' ')"
[[ "$published" == "caddy " ]] && ok "only caddy publishes ports" || bad "published by: ${published:-nobody}"
if grep -E '^caddy ' <<<"$ports" | grep -qE '(^|[ ,])(0\.0\.0\.0|\[::\]):'; then bad "caddy listens on all interfaces"; else ok "caddy is bound to one address only"; fi

echo "Model:"
out="$("${DC[@]}" exec -T core python - <<'PY' 2>&1
import httpx, os
r = httpx.post(os.environ["SQUSH_URL"] + "/v1/chat/completions", timeout=300, json={
  "model": "qwen4-35b-a3b-vision", "max_tokens": 64, "messages": [{"role": "user", "content": "Reply with the single word: pong"}]})
print(r.json()["choices"][0]["message"].get("content", "").strip()[:80])
PY
)"
[[ -n "$out" && "$out" != *Traceback* ]] && ok "chat completion: $out" || bad "chat completion failed: $out"
exit $fail
