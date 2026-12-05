#!/usr/bin/env bash
# deploy/host/switch-corpus.sh — point the alias the API reads at another corpus collection.
#
#   switch-corpus.sh <collection>
#
# The alias (deploy/corpus.json "alias") names the served corpus. Checks that <collection> is a
# collection (not an alias), is green, has the manifest's vector size, and (when it is
# corpus.json's collection) the manifest's point count; prints the alias's current target; then
# moves the alias in ONE request (delete + create: readers see the old target or the new one,
# never neither) and reads it back. A failed check stops before anything changes.
# Rollback: run it again with the previous target it printed.

set -euo pipefail
# shellcheck source=deploy/host/lib.sh
source "$(dirname "$0")/lib.sh"

[[ $# -eq 1 && -n "$1" ]] || die "usage: $0 <collection>"
COLLECTION="$1"
require_cmd curl
[[ -n "$PY" ]] || die "python3 is required"

MANIFEST="$DEPLOY_DIR/corpus.json"
[[ -f "$MANIFEST" ]] || die "no manifest at $MANIFEST"
ALIAS="$(json_get alias < "$MANIFEST")"
MANIFEST_COLLECTION="$(json_get collection < "$MANIFEST")"
EXPECTED_POINTS="$(json_get points < "$MANIFEST")"
EXPECTED_DIM="$(json_get vector_size < "$MANIFEST")"
[[ -n "$ALIAS" ]] || die "corpus.json has no \"alias\""
[[ "$COLLECTION" != "$ALIAS" ]] || die "'$COLLECTION' is the alias itself: name a collection"

curl -fsS --max-time 5 "$QDRANT_URL/healthz" > /dev/null || die "Qdrant not reachable at $QDRANT_URL"

# target NAME — the collection alias NAME points at, from $ALIASES ("" if NAME is no alias).
target() {
  "$PY" -c '
import json, sys
rows = json.loads(sys.argv[2])["result"]["aliases"]
print(next((r["collection_name"] for r in rows if r["alias_name"] == sys.argv[1]), ""))
' "$1" "$ALIASES"
}
ALIASES="$(curl -fsS --max-time 10 "$QDRANT_URL/aliases")" || die "could not list the aliases"
[[ -z "$(target "$COLLECTION")" ]] || die "'$COLLECTION' is an alias: name a collection"

# 1) The new target is ready to serve.
INFO="$(curl -fsS --max-time 10 "$QDRANT_URL/collections/$COLLECTION")" \
  || die "no collection '$COLLECTION'"
STATUS="$(json_get result.status <<< "$INFO")"
POINTS="$(json_get result.points_count <<< "$INFO")"
DIM="$(json_get result.config.params.vectors.size <<< "$INFO")"
[[ "$STATUS" == "green" ]] || die "'$COLLECTION' is $STATUS, not green: wait, then switch"
ok "'$COLLECTION' is green with $POINTS points"
[[ "$DIM" == "$EXPECTED_DIM" ]] || die "vector size $DIM, manifest says $EXPECTED_DIM"
ok "vector size $DIM"
if [[ "$COLLECTION" == "$MANIFEST_COLLECTION" ]]; then
  [[ "$POINTS" == "$EXPECTED_POINTS" ]] || die "points $POINTS, manifest says $EXPECTED_POINTS"
  ok "points match corpus.json"
fi

# 2) The switch.
PREVIOUS="$(target "$ALIAS")"
ok "alias '$ALIAS' now points at: ${PREVIOUS:-(no alias yet)}"
if [[ "$PREVIOUS" == "$COLLECTION" ]]; then
  ok "already serving '$COLLECTION': nothing to change"
  finish
fi
BODY="$("$PY" -c '
import json, sys
alias, collection, previous = sys.argv[1:4]
actions = [{"delete_alias": {"alias_name": alias}}] if previous else []
actions.append({"create_alias": {"collection_name": collection, "alias_name": alias}})
print(json.dumps({"actions": actions}))
' "$ALIAS" "$COLLECTION" "$PREVIOUS")"
curl -fsS --max-time 60 -X POST "$QDRANT_URL/collections/aliases" \
  -H 'Content-Type: application/json' -d "$BODY" > /dev/null \
  || die "alias update refused (one request: nothing changed)"

# 3) Read it back.
ALIASES="$(curl -fsS --max-time 10 "$QDRANT_URL/aliases")" || die "could not list the aliases"
NOW="$(target "$ALIAS")"
if [[ "$NOW" == "$COLLECTION" ]]; then
  ok "alias '$ALIAS' → '$COLLECTION' (was ${PREVIOUS:-none})"
else
  bad "alias '$ALIAS' → '${NOW:-none}', expected '$COLLECTION'"
fi
SERVED="$(curl -fsS --max-time 10 "$QDRANT_URL/collections/$ALIAS" | json_get result.points_count || true)"
if [[ "$SERVED" == "$POINTS" ]]; then ok "the alias answers with $SERVED points"; else bad "the alias answers with '${SERVED}' points, expected $POINTS"; fi
[[ -n "$PREVIOUS" ]] && info "rollback: $0 $PREVIOUS"
finish
