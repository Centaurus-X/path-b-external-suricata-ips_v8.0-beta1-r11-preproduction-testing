#!/usr/bin/env bash
# Path-B v8.0-beta1-r3 cleanup helper after accidental role/legacy installs.
set -euo pipefail

PURGE_SURICATA=0
PURGE_PROXY=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        --purge-suricata-package|--purge-old-suricata)
            PURGE_SURICATA=1
            shift
            ;;
        --purge-proxy-package)
            PURGE_PROXY=1
            shift
            ;;
        -h|--help)
            cat <<'HELP'
Usage:
  sudo bash scripts/cleanup-legacy-runtime.sh
  sudo bash scripts/cleanup-legacy-runtime.sh --purge-suricata-package
  sudo bash scripts/cleanup-legacy-runtime.sh --purge-proxy-package

Default cleanup keeps APT packages and configuration. Use purge options only
when you intentionally want package removal before a clean reinstall.
HELP
            exit 0
            ;;
        *)
            echo "Unknown argument: $1" >&2
            exit 2
            ;;
    esac
done

[[ $EUID -eq 0 ]] || { echo "run as root" >&2; exit 1; }

echo "Stopping Path-B/Squid/Suricata services if present..."
systemctl disable --now icap-suricata-server.service icap-suricata-engine.service squid.service suricata.service 2>/dev/null || true
systemctl reset-failed icap-suricata-server.service icap-suricata-engine.service squid.service suricata.service 2>/dev/null || true

echo "Removing transient FlowBus interfaces/namespaces if present..."
ip netns del pbfb-client 2>/dev/null || true
ip netns del pbfb-server 2>/dev/null || true
ip link del pbfb_suri_a 2>/dev/null || true
ip link del pbfb_suri_b 2>/dev/null || true

if [[ "$PURGE_PROXY" == "1" ]]; then
    echo "Purging squid packages..."
    apt-get purge -y squid-openssl squid squid-common squid-langpack || true
    apt-get autoremove -y || true
fi

if [[ "$PURGE_SURICATA" == "1" ]]; then
    echo "Purging Suricata packages..."
    apt-get purge -y suricata suricata-update suricata-oinkmaster || true
    apt-get autoremove -y || true
fi

systemctl daemon-reload
echo "Cleanup completed. Dedicated Path-B configs/logs were not deleted."
