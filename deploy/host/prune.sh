#!/usr/bin/env bash
# deploy/host/prune.sh — nightly retention (systemd timer): delete anonymous
# conversations idle for more than RETENTION_DAYS (backend/api/maintenance.py).

set -euo pipefail
# shellcheck source=deploy/host/lib.sh
source "$(dirname "$0")/lib.sh"

require_cmd docker
require_env_file
compose run --rm --no-deps -T api /app/.venv/bin/python -m api.maintenance prune < /dev/null \
  || die "prune failed"
ok "prune done (see the prune.done line above for the count)"
finish
