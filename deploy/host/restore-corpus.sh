#!/usr/bin/env bash
# deploy/host/restore-corpus.sh — load a Qdrant snapshot of the corpus into a NEW collection.
#
#   restore-corpus.sh <snapshot-file> [--collection NAME]
#
# Checks the file against deploy/corpus.json (sha256), refuses a name that is already a
# collection or an alias (a corpus is never overwritten: restore into a new name, then
# switch-corpus.sh), uploads it to the host-only Qdrant port, then verifies points / vector
# size against the manifest and that a stored vector finds itself as its own nearest
# neighbour. NAME defaults to corpus.json's "collection".

set -euo pipefail
# shellcheck source=deploy/host/lib.sh
source "$(dirname "$0")/lib.sh"

SNAPSHOT=""
COLLECTION=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --collection)
      COLLECTION="$2"
      shift 2
      ;;
    -*) die "unknown option $1" ;;
    *)
      SNAPSHOT="$1"
      shift
      ;;
  esac
done
[[ -n "$SNAPSHOT" ]] || die "usage: $0 <snapshot-file> [--collection NAME]"
require_cmd curl sha256sum
[[ -n "$PY" ]] || die "python3 is required"
[[ -f "$SNAPSHOT" ]] || die "no such file: $SNAPSHOT"

MANIFEST="$DEPLOY_DIR/corpus.json"
[[ -f "$MANIFEST" ]] || die "no manifest at $MANIFEST"
COLLECTION="${COLLECTION:-$(json_get collection < "$MANIFEST")}"
EXPECTED_POINTS="$(json_get points < "$MANIFEST")"
EXPECTED_DIM="$(json_get vector_size < "$MANIFEST")"
EXPECTED_SHA="$(json_get snapshot.sha256 < "$MANIFEST")"
[[ "$COLLECTION" =~ ^[a-z0-9_]+$ ]] || die "collection name must be lowercase letters, digits and underscores: '$COLLECTION'"

# 1) Integrity.
ACTUAL_SHA="$(sha256sum "$SNAPSHOT" | cut -d' ' -f1)"
if [[ -n "$EXPECTED_SHA" && "$ACTUAL_SHA" != "$EXPECTED_SHA" ]]; then
  die "sha256 mismatch: $ACTUAL_SHA, manifest says $EXPECTED_SHA"
fi
ok "snapshot sha256 ${ACTUAL_SHA:0:12}… $([[ -n "$EXPECTED_SHA" ]] && echo matches the manifest || echo '(manifest has none)')"

# 2) Qdrant up; the name is new (neither a collection nor an alias).
curl -fsS --max-time 5 "$QDRANT_URL/healthz" > /dev/null || die "Qdrant not reachable at $QDRANT_URL"
EXISTS="$(curl -fsS --max-time 10 "$QDRANT_URL/collections/$COLLECTION/exists" | json_get result.exists)" \
  || die "could not ask Qdrant whether '$COLLECTION' exists"
[[ "$EXISTS" == "False" ]] || die "collection '$COLLECTION' exists: restore into a new name"
ALIASES="$(curl -fsS --max-time 10 "$QDRANT_URL/aliases")" || die "could not list the aliases"
IS_ALIAS="$("$PY" -c '
import json, sys
names = [a["alias_name"] for a in json.load(sys.stdin)["result"]["aliases"]]
print(sys.argv[1] in names)' "$COLLECTION" <<< "$ALIASES")"
[[ "$IS_ALIAS" == "False" ]] || die "'$COLLECTION' is an alias: restore into a new name"
ok "target collection '$COLLECTION' is new"

# 3) Upload (Qdrant restores it as this collection).
START=$(date +%s)
curl -fsS --max-time 1800 -X POST \
  "$QDRANT_URL/collections/$COLLECTION/snapshots/upload?priority=snapshot&wait=true" \
  -H 'Content-Type: multipart/form-data' -F "snapshot=@$SNAPSHOT" > /dev/null \
  || die "snapshot upload failed"
ok "restored in $(($(date +%s) - START)) s"

# 4) Verify against the manifest.
INFO="$(curl -fsS --max-time 10 "$QDRANT_URL/collections/$COLLECTION")"
POINTS="$(json_get result.points_count <<< "$INFO")"
DIM="$(json_get result.config.params.vectors.size <<< "$INFO")"
STATUS="$(json_get result.status <<< "$INFO")"
if [[ "$POINTS" == "$EXPECTED_POINTS" ]]; then ok "points $POINTS"; else bad "points $POINTS, manifest says $EXPECTED_POINTS"; fi
if [[ "$DIM" == "$EXPECTED_DIM" ]]; then ok "vector size $DIM"; else bad "vector size $DIM, manifest says $EXPECTED_DIM"; fi
# Right after a restore Qdrant re-optimizes the segments: "yellow" (search already works)
# for a few minutes on the VM. Wait for green, up to 10 min; any other status fails now.
WAITED=0
while [[ "$STATUS" == "yellow" ]] && ((WAITED < 600)); do
  if ((WAITED == 0)); then info "status yellow (optimizing after the restore): waiting for green, up to 10 min"; fi
  sleep 10
  WAITED=$((WAITED + 10))
  STATUS="$(curl -fsS --max-time 10 "$QDRANT_URL/collections/$COLLECTION" | json_get result.status 2> /dev/null || echo unreachable)"
done
AFTER=""
((WAITED)) && AFTER=" after $WAITED s"
if [[ "$STATUS" == "green" ]]; then ok "status green$AFTER"; else bad "status $STATUS$AFTER"; fi

# 5) Search works: a stored vector must find its own point first.
PROBE="$(curl -fsS --max-time 10 -X POST "$QDRANT_URL/collections/$COLLECTION/points/scroll" \
  -H 'Content-Type: application/json' -d '{"limit":1,"with_payload":false,"with_vector":true}')"
QUERY="$("$PY" -c '
import json, sys
p = json.load(sys.stdin)["result"]["points"][0]
print(json.dumps({"query": p["vector"], "limit": 1}))
print(p["id"])' <<< "$PROBE")"
PROBE_ID="$(tail -n 1 <<< "$QUERY")"
TOP="$(curl -fsS --max-time 10 -X POST "$QDRANT_URL/collections/$COLLECTION/points/query" \
  -H 'Content-Type: application/json' -d "$(head -n 1 <<< "$QUERY")" | json_get result.points.0.id)"
if [[ "$TOP" == "$PROBE_ID" ]]; then ok "search: stored vector finds itself"; else bad "search: expected $PROBE_ID, got $TOP"; fi

finish
