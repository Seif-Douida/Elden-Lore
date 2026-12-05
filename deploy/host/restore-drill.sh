#!/usr/bin/env bash
# deploy/host/restore-drill.sh — prove the backups restore, without touching live data.
#
# Fetches the newest Postgres dump and the corpus snapshot from offsite storage,
# restores them into SCRATCH copies (database restore_drill, collection
# elden_ring_drill), checks them against the live ones, times it (that's the
# recovery time), then deletes the scratch copies. Record the result in
# deploy/README.md.

set -euo pipefail
# shellcheck source=deploy/host/lib.sh
source "$(dirname "$0")/lib.sh"

require_cmd docker curl
require_env_file
[[ -n "$PY" ]] || die "python3 is required"

DRILL_DB="restore_drill"
DRILL_COLLECTION="elden_ring_drill"
LIVE_COLLECTION="$(json_get collection < "$DEPLOY_DIR/corpus.json")"
WORK="$BACKUPS/drill"
REMOTE="$(remote)"
mkdir -p "$WORK"

psql_admin() { compose exec -T postgres psql -U elden -d postgres -v ON_ERROR_STOP=1 -q "$@" < /dev/null; }

# shellcheck disable=SC2329  # invoked by the EXIT trap
cleanup() {
  psql_admin -c "DROP DATABASE IF EXISTS $DRILL_DB WITH (FORCE)" > /dev/null 2>&1 || true
  curl -sS -X DELETE "$QDRANT_URL/collections/$DRILL_COLLECTION" > /dev/null 2>&1 || true
  rm -rf "$WORK"
}
trap cleanup EXIT

START=$(date +%s)

# ── Postgres ─────────────────────────────────────────────────────────────────
LATEST="$(rclone lsf "$REMOTE/pg/" --include 'pg-*.dump' | sort | tail -n 1)"
[[ -n "$LATEST" ]] || die "no Postgres dump found under $REMOTE/pg/"
rclone copy "$REMOTE/pg/$LATEST" /backups/drill/ --quiet
rclone copy "$REMOTE/pg/${LATEST%.dump}.counts.json" /backups/drill/ --quiet
ok "fetched $LATEST"

psql_admin -c "DROP DATABASE IF EXISTS $DRILL_DB WITH (FORCE)" -c "CREATE DATABASE $DRILL_DB" \
  || die "could not create $DRILL_DB"
compose exec -T postgres pg_restore -U elden -d "$DRILL_DB" --no-owner --exit-on-error \
  < "$WORK/$LATEST" || die "pg_restore failed"
PG_SECONDS=$(($(date +%s) - START))

RESTORED="$(compose exec -T postgres psql -U elden -d "$DRILL_DB" -At -c "select json_build_object(
  'conversations', (select count(*) from conversations),
  'messages', (select count(*) from messages),
  'daily_usage', (select count(*) from daily_usage),
  'alembic', (select version_num from alembic_version))" < /dev/null)"
LIVE_ALEMBIC="$(compose exec -T postgres psql -U elden -d elden_path -At \
  -c 'select version_num from alembic_version' < /dev/null)"
VERDICT="$("$PY" -c '
import json, sys
restored = json.loads(sys.argv[1])
sidecar = json.load(open(sys.argv[2]))
before, after = sidecar["before"], sidecar["after"]
problems = [
    f"{t}: {restored[t]} not in [{before[t]}, {after[t]}]"
    for t in ("conversations", "messages", "daily_usage")
    if not before[t] <= restored[t] <= after[t]
]
version, live = restored["alembic"], sys.argv[3]  # no backslash in f-strings (py3.10)
if version != live:
    problems.append(f"alembic {version} != live {live}")
print("; ".join(problems) or "ok")
' "$RESTORED" "$WORK/${LATEST%.dump}.counts.json" "$LIVE_ALEMBIC")"
if [[ "$VERDICT" == ok ]]; then
  ok "Postgres restored in ${PG_SECONDS}s: $RESTORED matches the counts taken at backup time"
else
  bad "Postgres restore mismatch: $VERDICT"
fi

# ── Corpus ───────────────────────────────────────────────────────────────────
SNAP="$(rclone lsf "$REMOTE/corpus/" --include '*.snapshot' | sort | tail -n 1)"
[[ -n "$SNAP" ]] || die "no corpus snapshot found under $REMOTE/corpus/"
Q_START=$(date +%s)
rclone copy "$REMOTE/corpus/$SNAP" /backups/drill/ --quiet
# restore-corpus.sh refuses an existing name: drop a copy an interrupted drill left behind.
curl -sS -X DELETE "$QDRANT_URL/collections/$DRILL_COLLECTION" > /dev/null 2>&1 || true
if "$(dirname "$0")/restore-corpus.sh" "$WORK/$SNAP" --collection "$DRILL_COLLECTION" \
  > "$WORK/restore-corpus.log" 2>&1; then
  ok "corpus $SNAP restored and verified in $(($(date +%s) - Q_START))s"
else
  bad "corpus restore failed:"
  tail -n 15 "$WORK/restore-corpus.log" >&2
fi

# Same answers as live: a live vector's top-5 neighbours, in both collections.
PROBE="$(curl -fsS -X POST "$QDRANT_URL/collections/$LIVE_COLLECTION/points/scroll" \
  -H 'Content-Type: application/json' -d '{"limit":1,"offset":1000,"with_payload":false,"with_vector":true}' \
  | "$PY" -c 'import json,sys; p=json.load(sys.stdin)["result"]["points"][0]; print(json.dumps({"query": p["vector"], "limit": 5}))')"
top5() {
  curl -fsS -X POST "$QDRANT_URL/collections/$1/points/query" -H 'Content-Type: application/json' \
    -d "$PROBE" | "$PY" -c 'import json,sys; print([p["id"] for p in json.load(sys.stdin)["result"]["points"]])'
}
if [[ "$(top5 "$LIVE_COLLECTION")" == "$(top5 "$DRILL_COLLECTION")" ]]; then
  ok "restored corpus returns the same top-5 as live"
else
  bad "restored corpus top-5 differs from live"
fi

ok "total recovery time $(($(date +%s) - START))s (scratch copies are deleted on exit)"
finish
