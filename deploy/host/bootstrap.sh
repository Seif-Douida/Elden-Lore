#!/usr/bin/env bash
# deploy/host/bootstrap.sh — host setup for Elden Path on the shared VM.
#
#   sudo deploy/host/bootstrap.sh [--dry-run]
#
# Re-runnable: every step checks first and only changes what is missing.
#   1. preflight: aarch64, Ubuntu, Docker ≥ 24 + Compose v2+, ≥ 10 GB free, docker group
#   2. a 4 GB swapfile if the host has no swap (vm.swappiness=10)
#   3. host firewall: Oracle's Ubuntu images REJECT everything but SSH in INPUT;
#      open 80/tcp, 443/tcp, 443/udp before that rule and persist it
#   4. /opt/elden-path/{backups}, owned by the deploy user; checks the .env mode
#   5. systemd timers: nightly backup (12:30 UTC) and retention (12:45 UTC)
# It touches nothing that belongs to other projects on this host.

set -euo pipefail
# shellcheck source=deploy/host/lib.sh
source "$(dirname "$0")/lib.sh"

DRY=0
[[ "${1:-}" == "--dry-run" ]] && DRY=1
run() {
  if ((DRY)); then info "would run: $*"; else "$@"; fi
}
if ((!DRY)) && [[ $EUID -ne 0 ]]; then die "run with sudo (or --dry-run)"; fi
OWNER="${SUDO_USER:-$(id -un)}"

echo "1. preflight"
ARCH="$(uname -m)"
if [[ "$ARCH" == aarch64 ]]; then ok "arch aarch64"; else die "arch $ARCH: the image is built for arm64 only"; fi
# shellcheck source=/dev/null
. /etc/os-release
if [[ "${ID:-}" == ubuntu ]]; then ok "$PRETTY_NAME"; else bad "not Ubuntu (${PRETTY_NAME:-unknown}): untested"; fi
DOCKER_MAJOR="$(docker version --format '{{.Server.Version}}' 2> /dev/null | cut -d. -f1)"
if [[ "${DOCKER_MAJOR:-0}" -ge 24 ]]; then ok "docker $DOCKER_MAJOR.x"; else die "docker ≥ 24 required"; fi
COMPOSE_V="$(docker compose version --short 2> /dev/null || true)"
if [[ -n "$COMPOSE_V" ]]; then ok "docker compose $COMPOSE_V"; else die "docker compose v2+ required"; fi
FREE_GB="$(df -BG --output=avail / | tail -n 1 | tr -dc '0-9')"
if [[ "$FREE_GB" -ge 10 ]]; then ok "${FREE_GB} GB free on /"; else die "only ${FREE_GB} GB free on /"; fi
if id -nG "$OWNER" | grep -qw docker; then
  ok "$OWNER is in the docker group"
else
  bad "$OWNER is not in the docker group: sudo usermod -aG docker $OWNER, then log in again"
fi
info "memory: $(free -h | awk '/^Mem:/ {print $2 " total, " $7 " available"}')"

echo "2. swap"
if swapon --show --noheadings | grep -q .; then
  ok "swap already on ($(swapon --show --noheadings | awk '{print $1 " " $3}' | paste -sd ' '))"
else
  run fallocate -l 4G /swapfile
  run chmod 600 /swapfile
  run mkswap /swapfile
  run swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || run sh -c 'echo "/swapfile none swap sw 0 0" >> /etc/fstab'
  ok "4 GB swapfile on"
fi
run sh -c 'echo "vm.swappiness=10" > /etc/sysctl.d/99-elden-path.conf'
run sysctl -q -p /etc/sysctl.d/99-elden-path.conf
ok "vm.swappiness=10"

echo "3. host firewall"
# Without root, iptables can't read the rules at all: say so instead of "nothing to open".
if ! INPUT_RULES="$(iptables -S INPUT 2> /dev/null)"; then
  if ((DRY)); then
    info "can't read the firewall rules without sudo: run the dry run with sudo to see this step"
  else
    bad "cannot read the host firewall (iptables -S INPUT)"
  fi
elif grep -q -- '-j REJECT' <<< "$INPUT_RULES"; then
  for spec in "tcp 80" "tcp 443" "udp 443"; do
    read -r proto port <<< "$spec"
    rule=(-p "$proto" -m state --state NEW -m "$proto" --dport "$port" -j ACCEPT)
    if iptables -C INPUT "${rule[@]}" 2> /dev/null; then
      ok "$port/$proto already open"
    else
      pos="$(iptables -L INPUT --line-numbers -n | awk '$2 == "REJECT" {print $1; exit}')"
      run iptables -I INPUT "$pos" "${rule[@]}"
      ok "$port/$proto opened (before the REJECT rule)"
    fi
  done
  if command -v netfilter-persistent > /dev/null; then
    run netfilter-persistent save > /dev/null
    ok "rules persisted (netfilter-persistent)"
  else
    bad "netfilter-persistent missing: rules won't survive a reboot (apt install iptables-persistent)"
  fi
else
  ok "no REJECT rule in INPUT: nothing to open on the host"
fi
info "the OCI security list must also allow 80/tcp, 443/tcp and 443/udp"

echo "4. directories"
run mkdir -p "$BACKUPS"
run chown "$OWNER": "$ELDEN_ROOT" "$BACKUPS"
ok "$ELDEN_ROOT and $BACKUPS owned by $OWNER"
if [[ -f "$ENV_FILE" ]]; then
  MODE="$(stat -c '%a' "$ENV_FILE")"
  if [[ "$MODE" == 600 ]]; then ok "$ENV_FILE is mode 600"; else bad "$ENV_FILE is mode $MODE: chmod 600 it"; fi
else
  bad "no $ENV_FILE yet: cp $DEPLOY_DIR/env.example $ENV_FILE && chmod 600 $ENV_FILE (password: openssl rand -hex 24)"
fi

echo "5. systemd timers"
for unit in "$DEPLOY_DIR"/host/systemd/*.service "$DEPLOY_DIR"/host/systemd/*.timer; do
  target="/etc/systemd/system/$(basename "$unit")"
  if ((DRY)); then
    info "would install $target"
  else
    sed -e "s|@USER@|$OWNER|g" -e "s|@ROOT@|$ELDEN_ROOT|g" "$unit" > "$target"
  fi
done
run systemctl daemon-reload
run systemctl enable --now elden-backup.timer elden-prune.timer
ok "timers enabled (systemctl list-timers 'elden-*')"

finish
