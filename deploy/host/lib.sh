#!/usr/bin/env bash
# deploy/host/lib.sh — shared helpers for the host scripts (sourced, not run).
#
# Every script: checks its preconditions first, prints one line per check, ends
# with a PASS/FAIL summary, and exits non-zero if anything failed. Paths can be
# overridden for a local rehearsal (ELDEN_ROOT, ELDEN_REPO, ELDEN_ENV_FILE).

# shellcheck disable=SC2034  # variables are used by the scripts that source this
ELDEN_ROOT="${ELDEN_ROOT:-/opt/elden-path}"
REPO="${ELDEN_REPO:-$ELDEN_ROOT/repo}"
ENV_FILE="${ELDEN_ENV_FILE:-$ELDEN_ROOT/.env}"
DEPLOY_DIR="$REPO/deploy"
PROJECT="elden-path"
IMAGE="ghcr.io/seif-douida/elden-path-api"
RCLONE_IMAGE="rclone/rclone:1.69"
QDRANT_URL="${QDRANT_URL:-http://127.0.0.1:6333}"
PY="$(command -v python3 || command -v python || true)"

# Commands that take no input get `< /dev/null` in the scripts: `docker compose
# exec -T` keeps stdin attached and would swallow the rest of a pasted block.
compose() {
  docker compose -p "$PROJECT" -f "$DEPLOY_DIR/compose.yaml" --env-file "$ENV_FILE" "$@"
}

# env_get KEY — the value of KEY in ENV_FILE. Reads the file; never executes it.
# Strips an inline " # comment", surrounding spaces and a Windows CR.
env_get() {
  local line
  line="$(grep -E "^$1=" "$ENV_FILE" 2>/dev/null | tail -n 1 || true)"
  line="${line#*=}"
  line="${line%% #*}"
  line="${line//$'\r'/}"
  line="$(printf '%s' "$line" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')"
  printf '%s' "$line"
}

# env_set KEY VALUE — replace (or append) KEY in ENV_FILE, keeping mode 600.
env_set() {
  local tmp
  tmp="$(mktemp)"
  grep -vE "^$1=" "$ENV_FILE" > "$tmp" || true
  printf '%s=%s\n' "$1" "$2" >> "$tmp"
  cat "$tmp" > "$ENV_FILE"
  rm -f "$tmp"
}

# json_get FIELD.PATH < json — tiny JSON reader (python is on every Ubuntu host).
json_get() {
  "$PY" -c '
import json, sys
value = json.load(sys.stdin)
for key in sys.argv[1].split("."):
    value = value[int(key)] if isinstance(value, list) else value.get(key)
    if value is None:
        break
print("" if value is None else value)
' "$1"
}

CHECKS=()
FAILED=0
ok() {
  CHECKS+=("PASS  $*")
  echo "  ok   $*"
}
bad() {
  CHECKS+=("FAIL  $*")
  FAILED=1
  echo "  FAIL $*" >&2
}
info() { echo "  ..   $*"; }

summary() {
  echo
  echo "── $(basename "$0") summary ─────────────────────────────"
  if ((${#CHECKS[@]})); then printf '%s\n' "${CHECKS[@]}"; fi
  if ((FAILED)); then echo "RESULT: FAIL"; else echo "RESULT: PASS"; fi
}

# die MESSAGE — record a failure, print the summary, stop.
die() {
  bad "$*"
  summary
  exit 1
}

finish() {
  summary
  exit "$FAILED"
}

require_cmd() {
  local c
  for c in "$@"; do
    command -v "$c" > /dev/null 2>&1 || die "missing command: $c"
  done
}

require_env_file() {
  [[ -f "$ENV_FILE" ]] || die "no env file at $ENV_FILE (copy deploy/env.example, chmod 600)"
}

# ── Offsite storage (OCI Object Storage through rclone, instance principal) ───
# rclone runs as a container, so the host needs nothing installed. The VM proves
# who it is to OCI (dynamic group + policy): no keys anywhere. Rehearsal:
# BACKUP_TARGET_DIR=<dir> swaps the bucket for a local directory.
BACKUPS="$ELDEN_ROOT/backups"

remote() {
  if [[ -n "${BACKUP_TARGET_DIR:-}" ]]; then
    printf '/target'
  else
    printf 'oos:%s' "$(env_get BACKUP_BUCKET)"
  fi
}

rclone() {
  local args=(run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp
    -v "$BACKUPS:/backups"
    -v "$DEPLOY_DIR/host/rclone.conf:/config/rclone/rclone.conf:ro"
    -e "RCLONE_CONFIG_OOS_NAMESPACE=$(env_get OCI_NAMESPACE)"
    -e "RCLONE_CONFIG_OOS_REGION=$(env_get OCI_REGION)")
  [[ -n "${BACKUP_TARGET_DIR:-}" ]] && args+=(-v "$BACKUP_TARGET_DIR:/target")
  docker "${args[@]}" "$RCLONE_IMAGE" "$@"
}
