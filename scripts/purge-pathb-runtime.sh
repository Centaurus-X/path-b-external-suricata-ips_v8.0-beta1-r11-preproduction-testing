#!/usr/bin/env bash
# Path-B v8.0-beta1-r4 — deterministic purge/cleanup helper.
# The script is intentionally idempotent. It can be used before a clean role
# installation to remove stale Path-B services, stale FlowBus links and mixed
# Ubuntu/OISF package states.
set -euo pipefail

ROLE="all"
PURGE_PACKAGES=0
WIPE_LOGS=0
UNMASK_DEFAULT_SERVICES=0

usage() {
    cat <<'HELP'
Usage:
  sudo bash scripts/purge-pathb-runtime.sh --role icap
  sudo bash scripts/purge-pathb-runtime.sh --role icap --purge-packages
  sudo bash scripts/purge-pathb-runtime.sh --role proxy --purge-packages
  sudo bash scripts/purge-pathb-runtime.sh --role all --purge-packages

Options:
  --role icap|proxy|all       Select what to clean. Default: all.
  --purge-packages            Purge Suricata/Squid packages for the selected role.
  --wipe-logs                 Remove Path-B/Squid/Suricata logs as well.
  --unmask-default-services   Unmask distribution suricata/squid units after cleanup.

Notes:
  - deployment.env is not removed.
  - Project archives and files in the current working directory are not removed.
  - The default distribution suricata.service is masked during ICAP cleanup,
    because Path-B starts Suricata through icap-suricata-engine.service.
HELP
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --role)
            ROLE="${2:-}"
            [[ -n "$ROLE" ]] || { echo "Missing value for --role" >&2; exit 2; }
            shift 2
            ;;
        --purge-packages|--purge-package|--purge)
            PURGE_PACKAGES=1
            shift
            ;;
        --wipe-logs)
            WIPE_LOGS=1
            shift
            ;;
        --unmask-default-services)
            UNMASK_DEFAULT_SERVICES=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Unknown argument: $1" >&2
            exit 2
            ;;
    esac
done

case "$ROLE" in
    icap|suricata|proxy|all) : ;;
    *) echo "Invalid role: $ROLE" >&2; exit 2 ;;
esac

[[ $EUID -eq 0 ]] || { echo "run as root" >&2; exit 1; }

log() { printf '[pathb-purge] %s\n' "$*"; }
warn() { printf '[warn] %s\n' "$*" >&2; }

package_known() {
    local package_name="${1:-}"
    [[ -n "$package_name" ]] || return 1
    dpkg-query -W -f='${Status}\n' "$package_name" >/dev/null 2>&1
}

package_installed_or_half_configured() {
    local package_name="${1:-}"
    [[ -n "$package_name" ]] || return 1
    dpkg-query -W -f='${db:Status-Abbrev}\n' "$package_name" 2>/dev/null | grep -qv '^un '
}

purge_package_if_known() {
    local package_name="${1:-}"
    [[ -n "$package_name" ]] || return 0
    if ! package_known "$package_name" && ! package_installed_or_half_configured "$package_name"; then
        return 0
    fi
    log "purge package: $package_name"
    apt-get purge -y "$package_name" || true
    dpkg --remove --force-depends "$package_name" 2>/dev/null || true
    dpkg --purge --force-all "$package_name" 2>/dev/null || true
}

safe_rm() {
    local path="${1:-}"
    [[ -n "$path" ]] || return 0
    case "$path" in
        /etc/icap-suricata|/etc/suricata-icap|/usr/local/lib/icap-suricata|/run/suricata-icap|/var/lib/suricata-icap|/etc/nftables.d/98-pathb-icap-vm.nft|/etc/systemd/system/icap-suricata-engine.service|/etc/systemd/system/icap-suricata-server.service|/etc/systemd/system/squid.service.d/override.conf|/etc/netplan/90-pathb-proxy.yaml|/etc/sysctl.d/90-pathb-proxy.conf|/etc/squid|/var/lib/ssl_db|/etc/nftables.conf)
            rm -rf "$path" || true
            ;;
        /var/log/icap-suricata|/var/log/suricata-icap|/var/log/squid)
            if [[ "$WIPE_LOGS" == "1" ]]; then rm -rf "$path" || true; fi
            ;;
        *)
            warn "refusing to remove unexpected path: $path"
            ;;
    esac
}

stop_unit_if_present() {
    local unit_name="${1:-}"
    [[ -n "$unit_name" ]] || return 0
    systemctl stop "$unit_name" 2>/dev/null || true
    systemctl disable "$unit_name" 2>/dev/null || true
    systemctl reset-failed "$unit_name" 2>/dev/null || true
}

mask_unit_if_present() {
    local unit_name="${1:-}"
    [[ -n "$unit_name" ]] || return 0
    systemctl mask "$unit_name" 2>/dev/null || true
}

unmask_unit_if_present() {
    local unit_name="${1:-}"
    [[ -n "$unit_name" ]] || return 0
    systemctl unmask "$unit_name" 2>/dev/null || true
}

cleanup_flowbus_links() {
    log "remove FlowBus namespaces and veth links"
    for ns in pbfb-client pbfb-server; do
        ip netns del "$ns" >/dev/null 2>&1 || true
    done
    for link_name in pbfb_suri_a pbfb_suri_b; do
        ip link del "$link_name" >/dev/null 2>&1 || true
    done
}

repair_package_state() {
    log "repair dpkg/apt state"
    dpkg --configure -a || true
    apt-get -f install -y || true
    apt-get autoremove -y || true
}

purge_icap_runtime() {
    log "clean ICAP/Suricata runtime"
    stop_unit_if_present icap-suricata-server.service
    stop_unit_if_present icap-suricata-engine.service
    stop_unit_if_present suricata.service
    pkill -TERM -f 'icap_suricata_server.py' 2>/dev/null || true
    pkill -TERM -f 'suricata.*suricata-icap' 2>/dev/null || true
    pkill -TERM -x suricata 2>/dev/null || true
    sleep 1
    pkill -KILL -f 'icap_suricata_server.py' 2>/dev/null || true
    pkill -KILL -f 'suricata.*suricata-icap' 2>/dev/null || true
    cleanup_flowbus_links
    safe_rm /etc/systemd/system/icap-suricata-engine.service
    safe_rm /etc/systemd/system/icap-suricata-server.service
    safe_rm /etc/icap-suricata
    safe_rm /etc/suricata-icap
    safe_rm /usr/local/lib/icap-suricata
    safe_rm /run/suricata-icap
    safe_rm /var/lib/suricata-icap
    safe_rm /etc/nftables.d/98-pathb-icap-vm.nft
    safe_rm /var/log/icap-suricata
    safe_rm /var/log/suricata-icap
    if [[ "$PURGE_PACKAGES" == "1" ]]; then
        repair_package_state
        purge_package_if_known suricata-update
        purge_package_if_known suricata
        purge_package_if_known oinkmaster
        purge_package_if_known snort-rules-default
        repair_package_state
    fi
}

purge_proxy_runtime() {
    log "clean Proxy/Squid runtime"
    stop_unit_if_present squid.service
    stop_unit_if_present c-icap.service
    stop_unit_if_present clamav-daemon.service
    stop_unit_if_present clamav-freshclam.service
    pkill -TERM -x squid 2>/dev/null || true
    pkill -TERM -f 'security_file_certgen' 2>/dev/null || true
    sleep 1
    safe_rm /etc/systemd/system/squid.service.d/override.conf
    safe_rm /etc/netplan/90-pathb-proxy.yaml
    safe_rm /etc/sysctl.d/90-pathb-proxy.conf
    safe_rm /etc/squid
    safe_rm /var/lib/ssl_db
    safe_rm /var/log/squid
    if [[ "$PURGE_PACKAGES" == "1" ]]; then
        repair_package_state
        purge_package_if_known squid-openssl
        purge_package_if_known squid
        purge_package_if_known squid-common
        purge_package_if_known squid-langpack
        purge_package_if_known c-icap
        purge_package_if_known libc-icap-mod-virus-scan
        purge_package_if_known clamav-daemon
        purge_package_if_known clamav-freshclam
        repair_package_state
    fi
}

case "$ROLE" in
    icap|suricata) purge_icap_runtime ;;
    proxy) purge_proxy_runtime ;;
    all) purge_icap_runtime; purge_proxy_runtime ;;
esac

if [[ "$UNMASK_DEFAULT_SERVICES" == "1" ]]; then
    unmask_unit_if_present suricata.service
    unmask_unit_if_present squid.service
fi

systemctl daemon-reload || true
log "purge completed"
