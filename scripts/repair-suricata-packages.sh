#!/usr/bin/env bash
# Path-B v8.0-beta1-r4 — repair/clean-install helper for Ubuntu/Noble Suricata packaging.
set -euo pipefail

INSTALL_REPO=1
INSTALL_RUNTIME=0
PURGE_SURICATA=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        --install-repo) INSTALL_REPO=1; shift ;;
        --no-repo) INSTALL_REPO=0; shift ;;
        --install-runtime) INSTALL_RUNTIME=1; shift ;;
        --purge-suricata|--clean-install) PURGE_SURICATA=1; shift ;;
        -h|--help)
            cat <<'HELP'
Usage:
  sudo bash scripts/repair-suricata-packages.sh
  sudo bash scripts/repair-suricata-packages.sh --install-runtime
  sudo bash scripts/repair-suricata-packages.sh --clean-install --install-runtime

Purpose:
  Repairs Ubuntu/Noble Suricata 7 -> OISF Suricata 8 package conflicts.
  The clean-install mode purges standalone suricata-update, suricata,
  oinkmaster and snort-rules-default before reinstalling Suricata.
HELP
            exit 0 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done

[[ $EUID -eq 0 ]] || { echo "run as root" >&2; exit 1; }

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

log() { printf '[pathb-repair] %s\n' "$*"; }
warn() { printf '[warn] %s\n' "$*" >&2; }

file_owned_by_package() {
    local file_path="${1:-}"
    local package_name="${2:-}"
    [[ -n "$file_path" && -n "$package_name" ]] || return 1
    dpkg -S "$file_path" 2>/dev/null | awk -F: '{print $1}' | grep -qx "$package_name"
}

log "stop Path-B/Suricata services"
systemctl stop icap-suricata-server.service icap-suricata-engine.service suricata.service 2>/dev/null || true
pkill -TERM -x suricata 2>/dev/null || true
sleep 1

if [[ "$PURGE_SURICATA" == "1" ]]; then
    log "clean Suricata/Path-B runtime through purge helper"
    bash "$ROOT_DIR/scripts/purge-pathb-runtime.sh" --role icap --purge-packages
else
    log "remove standalone suricata-update conflict package"
    apt-get purge -y suricata-update || true
    dpkg --remove --force-depends suricata-update 2>/dev/null || true
    dpkg --purge --force-all suricata-update 2>/dev/null || true
fi

if file_owned_by_package /usr/bin/suricata-update suricata-update; then
    warn "standalone suricata-update still owns /usr/bin/suricata-update"
    exit 1
fi

if [[ "$INSTALL_REPO" == "1" ]]; then
    log "ensure OISF Suricata stable PPA"
    apt-get update -qq || true
    apt-get install -y ca-certificates curl gnupg lsb-release software-properties-common >/dev/null || true
    if command -v add-apt-repository >/dev/null 2>&1; then
        add-apt-repository -y ppa:oisf/suricata-stable || true
    fi
fi

log "repair dpkg/apt state"
dpkg --configure -a || true
apt-get -f install -y || true
apt-get update -qq

if [[ "$INSTALL_RUNTIME" == "1" ]]; then
    log "install Suricata runtime without standalone suricata-update package"
    apt-get install -y python3 jq curl netcat-openbsd nftables iproute2 ethtool
    apt-get install -y suricata
    systemctl disable --now suricata.service 2>/dev/null || true
    systemctl mask suricata.service 2>/dev/null || true
fi

log "current Suricata package policy"
apt-cache policy suricata suricata-update || true
if command -v suricata >/dev/null 2>&1; then
    suricata -V || true
fi
dpkg -S /usr/bin/suricata-update 2>/dev/null || true

log "repair completed"
