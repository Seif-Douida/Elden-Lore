#!/usr/bin/env bash
# deploy/host/deploy.sh — deploy (or roll back to) one commit of main.
#
#   deploy.sh <commit-sha>          deploy that commit's image + deploy/ files
#   deploy.sh "$(cat /opt/elden-path/last-good)"    roll back
#
# Order matters: the image is pulled BEFORE anything changes, so a SHA that CI
# never built (or a private package) fails without touching the running stack.
# Rolling back across a database migration needs a manual `alembic downgrade`
# with the newer image first (see deploy/README.md).
#
# Rehearsal: ELDEN_SKIP_CHECKOUT=1 keeps the working copy as is; ELDEN_LOCAL_IMAGE=1
# uses a locally built image instead of pulling.

set -euo pipefail
# shellcheck source=deploy/host/lib.sh
source "$(dirname "$0")/lib.sh"

[[ $# -eq 1 ]] || {
  echo "usage: $0 <commit-sha>" >&2
  exit 2
}
SHA="$1"
[[ "$SHA" =~ ^[0-9a-f]{7,40}$ ]] || die "not a commit SHA: $SHA"
TAG="sha-${SHA:0:7}"

echo "Deploying $TAG"
require_cmd docker git curl
require_env_file
docker compose version > /dev/null 2>&1 || die "docker compose v2 is not available"

# 1) The deploy files from the same commit as the image.
if [[ "${ELDEN_SKIP_CHECKOUT:-0}" != 1 ]]; then
  git -C "$REPO" fetch --quiet origin || die "git fetch failed in $REPO"
  git -C "$REPO" cat-file -e "$SHA^{commit}" 2> /dev/null || die "commit $SHA not found in origin"
  git -C "$REPO" -c advice.detachedHead=false checkout --quiet --detach "$SHA" \
    || die "git checkout $SHA failed (local changes in $REPO?)"
  ok "deploy files at $(git -C "$REPO" rev-parse --short HEAD)"
fi

# 2) The image, before touching anything that runs.
if [[ "${ELDEN_LOCAL_IMAGE:-0}" == 1 ]]; then
  docker image inspect "$IMAGE:$TAG" > /dev/null 2>&1 || die "local image $IMAGE:$TAG not found"
  ok "local image $IMAGE:$TAG"
else
  docker pull --quiet "$IMAGE:$TAG" > /dev/null \
    || die "cannot pull $IMAGE:$TAG (CI not finished for this commit, or the package is private)"
  ok "pulled $IMAGE:$TAG"
fi

# 3) Remember what was running, for a rollback.
PREVIOUS="$(env_get API_TAG)"
if [[ -n "$PREVIOUS" && "$PREVIOUS" != "$TAG" && "$PREVIOUS" != "sha-0000000" ]]; then
  printf '%s\n' "${PREVIOUS#sha-}" > "$ELDEN_ROOT/last-good"
  info "previous tag $PREVIOUS saved to $ELDEN_ROOT/last-good"
fi
env_set API_TAG "$TAG"

# 4) Up, and wait for every healthcheck.
if compose up -d --remove-orphans --wait --wait-timeout 300; then
  ok "stack healthy"
else
  bad "stack did not become healthy within 300 s"
  compose ps
  compose logs --tail 40 api migrate || true
  echo "Roll back with: $0 $(cat "$ELDEN_ROOT/last-good" 2> /dev/null || echo '<previous-sha>')" >&2
  finish
fi

# 5) End to end through Caddy + TLS, from this host. Caddy has no healthcheck, and on
#    a first deploy it gets its certificate seconds after it starts: retry for 90 s.
DOMAIN="$(env_get API_DOMAIN)"
CURL_TLS=()
[[ "$DOMAIN" == "localhost" ]] && CURL_TLS=(--insecure) # rehearsal: Caddy's local CA
health() {
  curl -fsS "${CURL_TLS[@]}" --max-time 10 --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/health"
}
HEALTH=""
for attempt in $(seq 1 18); do
  if HEALTH="$(health 2> /dev/null)"; then break; fi
  HEALTH=""
  if ((attempt == 1)); then info "waiting for Caddy (certificate), up to 90 s"; fi
  sleep 5
done
if [[ -z "$HEALTH" ]]; then
  LAST_ERROR="$(health 2>&1 > /dev/null | tail -n 1 || true)" # set -e: curl fails here
  bad "https://$DOMAIN/health unreachable through Caddy after 90 s ($LAST_ERROR); check DNS, ports 80/443, and: docker compose -p $PROJECT logs caddy"
elif [[ "$(json_get ready <<< "$HEALTH")" == "True" ]]; then
  ok "https://$DOMAIN/health ready"
else
  bad "https://$DOMAIN/health not ready: $HEALTH"
fi

compose ps --format 'table {{.Service}}\t{{.Status}}'
finish
