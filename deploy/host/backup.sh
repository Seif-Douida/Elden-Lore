#!/usr/bin/env bash
# deploy/host/backup.sh — nightly Postgres backup to Object Storage (systemd timer).
#
# pg_dump (custom format) → check it is readable → row counts before/after the
# dump (the restore drill compares against them) → copy offsite under pg/ →
# keep 30 days offsite, 3 days on the VM. The corpus (Qdrant) isn't here: it only
# changes on re-ingest and is stored once per version under corpus/.

set -euo pipefail
# shellcheck source=deploy/host/lib.sh
source "$(dirname "$0")/lib.sh"

require_cmd docker
require_env_file
mkdir -p "$BACKUPS"

TS="$(date -u +%Y%m%dT%H%M%SZ)"
NAME="pg-$TS"
COUNT_SQL="select json_build_object(
  'conversations', (select count(*) from conversations),
  'messages', (select count(*) from messages),
  'daily_usage', (select count(*) from daily_usage),
  'alembic', (select version_num from alembic_version))"

counts() { compose exec -T postgres psql -U elden -d elden_path -At -c "$COUNT_SQL" < /dev/null; }

BEFORE="$(counts)" || die "postgres not reachable (is the stack up?)"
compose exec -T postgres pg_dump -U elden -d elden_path -Fc < /dev/null > "$BACKUPS/$NAME.dump" \
  || die "pg_dump failed"
AFTER="$(counts)"
[[ -s "$BACKUPS/$NAME.dump" ]] || die "dump is empty"
compose exec -T postgres pg_restore --list < "$BACKUPS/$NAME.dump" > /dev/null \
  || die "dump is unreadable (pg_restore --list)"
printf '{"before": %s, "after": %s}\n' "$BEFORE" "$AFTER" > "$BACKUPS/$NAME.counts.json"
ok "$NAME.dump ($(du -h "$BACKUPS/$NAME.dump" | cut -f1)), counts $AFTER"

REMOTE="$(remote)"
rclone copy "/backups/$NAME.dump" "$REMOTE/pg/" --quiet || die "offsite copy failed ($REMOTE)"
rclone copy "/backups/$NAME.counts.json" "$REMOTE/pg/" --quiet || die "offsite copy failed (counts)"
ok "copied to $REMOTE/pg/"

rclone delete "$REMOTE/pg/" --min-age 30d --quiet || bad "offsite retention failed"
find "$BACKUPS" -maxdepth 1 -name 'pg-*' -mtime +3 -delete
OFFSITE="$(rclone lsf "$REMOTE/pg/" --include 'pg-*.dump' | wc -l | tr -d ' ')"
ok "retention applied: $OFFSITE dumps offsite (30 d), local kept 3 d"

finish
