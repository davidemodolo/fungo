#!/usr/bin/env bash
# Encrypted, deduplicated backup of the state of Fungo with restic (run through its Docker image,
# nothing to install on the host).
#
# What is saved: both SQLite databases (consistent copies), the memory files, the ntfy data.
# What is not: models, container images, caches (all can be rebuilt or downloaded again).
#
# One-off setup (the repository can be a folder, an external disk or any restic backend):
#   export FUNGO_BACKUP_DIR=/path/to/backup/folder          # where the repository lives
#   echo 'a long passphrase' > ~/.fungo-restic-pass && chmod 600 ~/.fungo-restic-pass
#   scripts/backup.sh init
# Then, for every backup (or from a nightly timer, see docs/user/guide.md):
#   scripts/backup.sh
# Restore into a folder (then copy back with the stack stopped):
#   scripts/backup.sh restore /tmp/fungo-restore
set -euo pipefail
cd "$(dirname "$0")/.."
: "${FUNGO_BACKUP_DIR:?set FUNGO_BACKUP_DIR (see the comments in this script)}"
PASS_FILE="${FUNGO_BACKUP_PASS_FILE:-$HOME/.fungo-restic-pass}"
[[ -f "$PASS_FILE" ]] || { echo "missing passphrase file $PASS_FILE" >&2; exit 1; }
IMAGE="restic/restic:0.18.0"
mkdir -p "$FUNGO_BACKUP_DIR"

restic() { # restic <args...>   (repository at /repo, staged data at /stage, restore target at /restore)
  docker run --rm --user "$(id -u):$(id -g)" -e RESTIC_REPOSITORY=/repo -e RESTIC_PASSWORD_FILE=/pass \
    -e RESTIC_CACHE_DIR=/tmp/restic-cache -v "$FUNGO_BACKUP_DIR:/repo" -v "$PASS_FILE:/pass:ro" \
    ${STAGE:+-v "$STAGE:/stage:ro"} ${RESTORE:+-v "$RESTORE:/restore"} "$IMAGE" "$@"
}

case "${1:-backup}" in
  init) restic init ;;
  restore)
    RESTORE="$(mkdir -p "${2:?usage: backup.sh restore <target folder>}" && cd "$2" && pwd)"
    restic restore latest --target /restore ;;
  backup)
    STAGE="$(mktemp -d)"; trap 'rm -rf "$STAGE"' EXIT
    mkdir -p "$STAGE/core" "$STAGE/gatekeeper"
    for db in core/core.sqlite gatekeeper/gatekeeper.sqlite; do
      [[ -f "data/$db" ]] || continue
      python3 - "data/$db" "$STAGE/$db" <<'PY'
import sqlite3, sys   # SQLite online backup: consistent even while the service writes
src = sqlite3.connect(sys.argv[1]); dst = sqlite3.connect(sys.argv[2]); src.backup(dst); dst.close(); src.close()
PY
    done
    [[ -d data/core/memory ]] && cp -a data/core/memory "$STAGE/core/"
    [[ -d data/ntfy ]] && cp -a data/ntfy "$STAGE/"
    export STAGE
    restic backup /stage --tag fungo --host fungo
    restic forget --tag fungo --keep-daily 7 --keep-weekly 4 --keep-monthly 6 --prune ;;
  *) echo "usage: backup.sh [init|backup|restore <folder>]" >&2; exit 2 ;;
esac
