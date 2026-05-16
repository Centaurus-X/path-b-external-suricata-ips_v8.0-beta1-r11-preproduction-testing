#!/usr/bin/env bash
# =============================================================================
# Path-B v8.0-beta1-r4 — installer for the external ICAP/Suricata FlowBus VM
# Squid cleartext ICAP -> FlowBus synthetic live flows -> Suricata AF_PACKET IPS
# =============================================================================
set -euo pipefail

ENV_FILE=""
ACTION="install"
INSTALL_REPO="${INSTALL_SURICATA_REPO:-0}"
PURGE_OLD_SURICATA="${PURGE_OLD_SURICATA:-0}"
REINSTALL_SURICATA="${REINSTALL_SURICATA:-0}"
SURICATA_MIN_MAJOR="${SURICATA_MIN_MAJOR:-8}"
SURICATA_UPDATE_STANDALONE="${SURICATA_UPDATE_STANDALONE:-auto}"
ENABLE_FIREWALL="${ENABLE_FIREWALL:-1}"
SETUP_FLOWBUS_LAB="${SETUP_FLOWBUS_LAB:-1}"
FORCE_FIREWALL=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --env|--config) ENV_FILE="$2"; shift 2 ;;
        --install-suricata-repo) INSTALL_REPO="1"; shift ;;
        --purge-old-suricata|--purge-suricata-first|--purge-suricata-package) PURGE_OLD_SURICATA="1"; shift ;;
        --reinstall-suricata) REINSTALL_SURICATA="1"; shift ;;
        --suricata-min-major) SURICATA_MIN_MAJOR="${2:-}"; [[ -n "$SURICATA_MIN_MAJOR" ]] || { echo "Missing value for --suricata-min-major" >&2; exit 2; }; shift 2 ;;
        --allow-suricata-7) SURICATA_MIN_MAJOR="7"; shift ;;
        --setup-flowbus-lab) SETUP_FLOWBUS_LAB="1"; shift ;;
        --no-flowbus-lab) SETUP_FLOWBUS_LAB="0"; shift ;;
        --no-firewall) FORCE_FIREWALL="0"; shift ;;
        --uninstall) ACTION="uninstall"; shift ;;
        -h|--help) sed -n '1,120p' "$0"; exit 0 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done

if [[ -z "$ENV_FILE" ]]; then
    SCRIPT_PRE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    ROOT_PRE_DIR="$(cd "$SCRIPT_PRE_DIR/../.." && pwd)"
    if [[ -r "$ROOT_PRE_DIR/deployment.env" ]]; then
        ENV_FILE="$ROOT_PRE_DIR/deployment.env"
    fi
fi

if [[ -n "$ENV_FILE" ]]; then
    [[ -r "$ENV_FILE" ]] || { echo "ENV file is not readable: $ENV_FILE" >&2; exit 1; }
    # shellcheck disable=SC1090
    . "$ENV_FILE"
fi
if [[ -n "$FORCE_FIREWALL" ]]; then ENABLE_FIREWALL="$FORCE_FIREWALL"; fi

C_OK='\033[1;32m'; C_WARN='\033[1;33m'; C_ERR='\033[1;31m'; C_END='\033[0m'
log() { printf "${C_OK}[pathb-icap]${C_END} %s\n" "$*"; }
warn() { printf "${C_WARN}[warn]${C_END} %s\n" "$*" >&2; }
die() { printf "${C_ERR}[fail]${C_END} %s\n" "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "run this command as root"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
ROOT_DIR="$(cd "$BASE_DIR/.." && pwd)"
SRC_DIR="$BASE_DIR/src"
CONFIG_DIR="$BASE_DIR/configs"
RULES_DIR="$BASE_DIR/rules"
CERT_EXPORT_DIR="$ROOT_DIR/certs/suricata"

ETC_SURI="/etc/suricata-icap"
ETC_ICAP="/etc/icap-suricata"
LIB_DIR="/usr/local/lib/icap-suricata"
LOG_SURI="/var/log/suricata-icap"
LOG_ICAP="/var/log/icap-suricata"
RUN_SURI="/run/suricata-icap"
NFT_INCLUDE="/etc/nftables.d/98-pathb-icap-vm.nft"

is_auto() { case "${1:-}" in ""|auto|AUTO|detect|DETECT) return 0 ;; *) return 1 ;; esac; }
is_true() { case "${1:-}" in 1|yes|YES|true|TRUE|on|ON) return 0 ;; *) return 1 ;; esac; }

detect_primary_if() { ip -o route get 1.1.1.1 2>/dev/null | awk '{for (i=1;i<=NF;i++) if ($i=="dev") {print $(i+1); exit}}'; }
detect_ip_for_if() { ip -o -4 addr show dev "$1" scope global 2>/dev/null | awk '{print $4}' | head -1 | cut -d/ -f1; }
detect_prefix_for_if() { ip -o -4 addr show dev "$1" scope global 2>/dev/null | awk '{print $4}' | head -1 | cut -d/ -f2; }

cidr_from_ip_prefix() {
    python3 - "$1" "$2" <<'PYCODE'
import ipaddress
import sys
try:
    print(ipaddress.ip_network(f"{sys.argv[1]}/{int(sys.argv[2])}", strict=False))
except Exception:
    raise SystemExit(1)
PYCODE
}

join_csv_unique() {
    awk -v RS=',' 'NF {gsub(/^ +| +$/,"",$0); if ($0 && !seen[$0]++) out=(out?out ",":"") $0} END {print out}' <<<"$1"
}

derive_config() {
    local primary_if detected_ip detected_prefix
    primary_if="$(detect_primary_if || true)"
    [[ -n "$primary_if" ]] || primary_if="eth0"

    PATHB_INTERFACE="${PATHB_INTERFACE:-auto}"
    if is_auto "$PATHB_INTERFACE"; then MGMT_IF="${MGMT_IF:-$primary_if}"; else MGMT_IF="${MGMT_IF:-$PATHB_INTERFACE}"; fi
    if is_auto "$MGMT_IF"; then MGMT_IF="$primary_if"; fi

    detected_ip="$(detect_ip_for_if "$MGMT_IF" || true)"
    detected_prefix="$(detect_prefix_for_if "$MGMT_IF" || true)"
    [[ -n "$detected_prefix" ]] || detected_prefix="${PATHB_NET_PREFIX:-24}"

    ICAP_BIND="${ICAP_BIND:-auto}"
    if is_auto "$ICAP_BIND"; then
        if is_auto "${PATHB_SURICATA_IP:-auto}"; then ICAP_BIND="${detected_ip:-10.10.99.30}"; else ICAP_BIND="$PATHB_SURICATA_IP"; fi
    fi
    ICAP_PORT="${ICAP_PORT:-1345}"
    HEALTH_BIND="${HEALTH_BIND:-auto}"
    if is_auto "$HEALTH_BIND"; then HEALTH_BIND="$ICAP_BIND"; fi
    HEALTH_PORT="${HEALTH_PORT:-2345}"
    ICAP_WORKERS="${ICAP_WORKERS:-32}"

    ALLOWED_CIDR="${ALLOWED_CIDR:-auto}"
    if is_auto "$ALLOWED_CIDR"; then
        if ! is_auto "${PATHB_NET_CIDR:-auto}"; then
            ALLOWED_CIDR="$PATHB_NET_CIDR"
        else
            ALLOWED_CIDR="$(cidr_from_ip_prefix "${detected_ip:-$ICAP_BIND}" "$detected_prefix" 2>/dev/null || printf '0.0.0.0/0')"
        fi
    fi
    ALLOWED_CLIENTS="${ALLOWED_CLIENTS:-auto}"
    if is_auto "$ALLOWED_CLIENTS"; then
        if is_auto "${PATHB_PROXY_IP:-auto}"; then ALLOWED_CLIENTS="127.0.0.1,${ICAP_BIND}"; else ALLOWED_CLIENTS="127.0.0.1,${PATHB_PROXY_IP},${ICAP_BIND}"; fi
    fi
    ALLOWED_CLIENTS="$(join_csv_unique "$ALLOWED_CLIENTS")"

    ANALYSIS_BACKEND="${ANALYSIS_BACKEND:-flowbus-live}"
    EVE_PATH="${EVE_PATH:-/var/log/suricata-icap/eve.json}"
    FLOWBUS_CLIENT_IFACE="${FLOWBUS_CLIENT_IFACE:-pbfb_suri_a}"
    FLOWBUS_SERVER_IFACE="${FLOWBUS_SERVER_IFACE:-pbfb_suri_b}"
    FLOWBUS_ENGINE_CONCURRENCY="${FLOWBUS_ENGINE_CONCURRENCY:-$ICAP_WORKERS}"
    FLOWBUS_EGRESS_PROBE="${FLOWBUS_EGRESS_PROBE:-1}"
    FLOWBUS_EGRESS_GRACE_MS="${FLOWBUS_EGRESS_GRACE_MS:-150}"
    FLOWBUS_NO_EGRESS_POLICY="${FLOWBUS_NO_EGRESS_POLICY:-allow}"
    FLOWBUS_EGRESS_ACCEPT_METHODS="${FLOWBUS_EGRESS_ACCEPT_METHODS:-REQMOD}"
    FLOWBUS_TX_MODE="${FLOWBUS_TX_MODE:-netns-endpoint}"
    FLOWBUS_CLIENT_NS="${FLOWBUS_CLIENT_NS:-pbfb-client}"
    FLOWBUS_SERVER_NS="${FLOWBUS_SERVER_NS:-pbfb-server}"
    FLOWBUS_CLIENT_NS_IFACE="${FLOWBUS_CLIENT_NS_IFACE:-pbfb_a0}"
    FLOWBUS_SERVER_NS_IFACE="${FLOWBUS_SERVER_NS_IFACE:-pbfb_b0}"
    FLOWBUS_SIMULATION_FALLBACK="${FLOWBUS_SIMULATION_FALLBACK:-0}"
    FLOWBUS_INTER_PACKET_SLEEP_US="${FLOWBUS_INTER_PACKET_SLEEP_US:-0}"
    EVE_EVENT_INDEX_ENABLED="${EVE_EVENT_INDEX_ENABLED:-1}"
    EVE_EVENT_POLL_S="${EVE_EVENT_POLL_S:-0.02}"
    EVE_EVENT_INDEX_MAX_EVENTS="${EVE_EVENT_INDEX_MAX_EVENTS:-8192}"
    SURICATA_ENGINE_SCHEDULER="${SURICATA_ENGINE_SCHEDULER:-least-inflight}"
    SURICATA_ENGINE_POOL="${SURICATA_ENGINE_POOL:-fb0|${FLOWBUS_CLIENT_IFACE}|${FLOWBUS_SERVER_IFACE}|${EVE_PATH}|${FLOWBUS_ENGINE_CONCURRENCY}|live|${FLOWBUS_CLIENT_NS}|${FLOWBUS_CLIENT_NS_IFACE}|${FLOWBUS_SERVER_NS}|${FLOWBUS_SERVER_NS_IFACE}|${FLOWBUS_TX_MODE}}"

    FAIL_CLOSED="${FAIL_CLOSED:-0}"
    WAIT_TIMEOUT_MS="${WAIT_TIMEOUT_MS:-500}"
    REQMOD_WAIT_TIMEOUT_MS="${REQMOD_WAIT_TIMEOUT_MS:-450}"
    RESPMOD_WAIT_TIMEOUT_MS="${RESPMOD_WAIT_TIMEOUT_MS:-450}"
    MAX_REQUEST_BYTES="${MAX_REQUEST_BYTES:-33554432}"
    ICAP_READ_TIMEOUT_S="${ICAP_READ_TIMEOUT_S:-0.8}"
    ICAP_PREVIEW_ENABLE="${ICAP_PREVIEW_ENABLE:-1}"
    ICAP_PREVIEW_SIZE="${ICAP_PREVIEW_SIZE:-32768}"
    RESPMOD_ENABLED="${RESPMOD_ENABLED:-1}"
    RESPMOD_PREVIEW_SCAN="${RESPMOD_PREVIEW_SCAN:-1}"
    RESPMOD_MAX_SCAN_BYTES="${RESPMOD_MAX_SCAN_BYTES:-1048576}"
    RESPMOD_SKIP_COMPRESSED="${RESPMOD_SKIP_COMPRESSED:-0}"
    RESPMOD_SCAN_ALL_CONTENT_TYPES="${RESPMOD_SCAN_ALL_CONTENT_TYPES:-1}"
    RESPMOD_SCAN_SMALL_BODIES_BYTES="${RESPMOD_SCAN_SMALL_BODIES_BYTES:-1048576}"
    RESPMOD_FORCE_SCAN_MARKERS="${RESPMOD_FORCE_SCAN_MARKERS:-EICAR-STANDARD-ANTIVIRUS-TEST-FILE,PROXYLAB-ICAP-RESPONSE-TRIGGER}"
    BLOCK_SID_RANGES="${BLOCK_SID_RANGES:-9100500-9100999}"
    BLOCK_ON_ANY_ALERT="${BLOCK_ON_ANY_ALERT:-0}"
    LOG_PATH="${LOG_PATH:-/var/log/icap-suricata/server.log}"
    LOG_CLIENT_ABORTS="${LOG_CLIENT_ABORTS:-0}"
    LOG_INCOMPLETE_READS="${LOG_INCOMPLETE_READS:-0}"
    LOG_MONITOR_ALERTS="${LOG_MONITOR_ALERTS:-0}"
    REQMOD_STATIC_BYPASS_ENABLED="${REQMOD_STATIC_BYPASS_ENABLED:-0}"
    REQMOD_STATIC_BYPASS_EXTENSIONS="${REQMOD_STATIC_BYPASS_EXTENSIONS:-css,js,mjs,map,png,jpg,jpeg,gif,webp,svg,ico,avif,bmp,woff,woff2,ttf,otf,eot,mp4,webm,mp3,m4a,m4v,ogg,wav,wasm,json}"
    REQMOD_STATIC_BYPASS_LOG_SAMPLE_RATE="${REQMOD_STATIC_BYPASS_LOG_SAMPLE_RATE:-0}"
    LATENCY_SAMPLE_EVERY="${LATENCY_SAMPLE_EVERY:-200}"
    SLOW_REQUEST_LOG_MS="${SLOW_REQUEST_LOG_MS:-250}"

    log "Configuration: IF=${MGMT_IF} ICAP=${ICAP_BIND}:${ICAP_PORT} HEALTH=${HEALTH_BIND}:${HEALTH_PORT} BACKEND=${ANALYSIS_BACKEND} FLOWBUS=${FLOWBUS_CLIENT_IFACE}<->${FLOWBUS_SERVER_IFACE}"
}

print_apt_suricata_policy() {
    apt-cache policy suricata 2>/dev/null | sed 's/^/[apt-policy] /' >&2 || true
}


dpkg_package_known() {
    local package_name="${1:-}"
    [[ -n "$package_name" ]] || return 1
    dpkg-query -W -f='${Status}\n' "$package_name" >/dev/null 2>&1
}

dpkg_file_owner_is() {
    local file_path="${1:-}"
    local package_name="${2:-}"
    [[ -n "$file_path" && -n "$package_name" ]] || return 1
    dpkg -S "$file_path" 2>/dev/null | awk -F: '{print $1}' | grep -qx "$package_name"
}

repair_dpkg_state_best_effort() {
    dpkg --configure -a >/dev/null 2>&1 || true
    apt-get -f install -y >/dev/null 2>&1 || true
}

POLICY_RCD_BACKUP=""
POLICY_RCD_OWNED=0

install_policy_rcd_guard() {
    # Prevent package post-install hooks from starting the distribution
    # suricata.service before Path-B writes its FlowBus configuration.
    if [[ -e /usr/sbin/policy-rc.d ]]; then
        POLICY_RCD_BACKUP="/tmp/pathb-policy-rc.d.$$.bak"
        cp -a /usr/sbin/policy-rc.d "$POLICY_RCD_BACKUP" || true
    else
        POLICY_RCD_BACKUP=""
    fi
    cat > /usr/sbin/policy-rc.d <<'CONF'
#!/bin/sh
exit 101
CONF
    chmod 0755 /usr/sbin/policy-rc.d
    POLICY_RCD_OWNED=1
}

remove_policy_rcd_guard() {
    if [[ "$POLICY_RCD_OWNED" != "1" ]]; then
        return 0
    fi
    if [[ -n "$POLICY_RCD_BACKUP" && -e "$POLICY_RCD_BACKUP" ]]; then
        mv -f "$POLICY_RCD_BACKUP" /usr/sbin/policy-rc.d || true
    else
        rm -f /usr/sbin/policy-rc.d || true
    fi
    POLICY_RCD_OWNED=0
}
trap remove_policy_rcd_guard EXIT

purge_known_package_best_effort() {
    local package_name="${1:-}"
    [[ -n "$package_name" ]] || return 0
    if ! dpkg_package_known "$package_name"; then
        return 0
    fi
    warn "purging package ${package_name} to avoid mixed Suricata packaging"
    apt-get purge -y "$package_name" || true
    if dpkg_package_known "$package_name"; then
        dpkg --remove --force-depends "$package_name" 2>/dev/null || true
        dpkg --purge --force-all "$package_name" 2>/dev/null || true
    fi
}

remove_suricata_update_conflict() {
    # Ubuntu/Noble can have a standalone 'suricata-update' package that owns
    # /usr/bin/suricata-update. OISF Suricata 8 packages may ship the same path
    # inside the 'suricata' package. The standalone package must be removed
    # before installing Suricata 8 from the OISF PPA.
    if dpkg_package_known "suricata-update" || dpkg_file_owner_is "/usr/bin/suricata-update" "suricata-update"; then
        warn "detected standalone suricata-update package; removing before Suricata 8 install"
        systemctl stop suricata.service icap-suricata-engine.service icap-suricata-server.service 2>/dev/null || true
        apt-get purge -y suricata-update || true
        dpkg --remove --force-depends suricata-update 2>/dev/null || true
        dpkg --purge --force-all suricata-update 2>/dev/null || true
    fi
    if dpkg_file_owner_is "/usr/bin/suricata-update" "suricata-update"; then
        die "standalone suricata-update still owns /usr/bin/suricata-update after purge"
    fi
}

suricata_package_args() {
    if [[ "$INSTALL_REPO" == "1" ]]; then
        printf '%s\n' suricata python3 jq curl netcat-openbsd nftables iproute2 ethtool
        return 0
    fi
    printf '%s\n' suricata python3 jq curl netcat-openbsd nftables iproute2 ethtool
    if [[ "$SURICATA_UPDATE_STANDALONE" == "1" ]]; then
        printf '%s\n' suricata-update
    fi
}

apt_install_runtime_packages() {
    local reinstall_flag="${1:-0}"
    local base_packages=()
    mapfile -t base_packages < <(suricata_package_args | grep -vx 'suricata')
    if [[ "${#base_packages[@]}" -gt 0 ]]; then
        apt-get install -y "${base_packages[@]}"
    fi
    if [[ "$reinstall_flag" == "1" ]] && dpkg-query -W suricata >/dev/null 2>&1; then
        apt-get install -y --reinstall suricata
    else
        apt-get install -y suricata
    fi
}

install_runtime_packages_with_repair() {
    local reinstall_flag="${1:-0}"
    if apt_install_runtime_packages "$reinstall_flag"; then
        return 0
    fi
    warn "first package installation attempt failed; running Suricata package conflict repair"
    remove_suricata_update_conflict
    repair_dpkg_state_best_effort
    apt_install_runtime_packages "0"
}

suricata_major() {
    suricata -V 2>/dev/null | awk '{for (i=1;i<=NF;i++) if ($i ~ /^[0-9]+\./) {split($i, v, "."); print v[1]; exit}}'
}

require_suricata_major() {
    local minimum_major="$1"
    local detected_major=""
    [[ -n "$minimum_major" && "$minimum_major" =~ ^[0-9]+$ && "$minimum_major" -gt 0 ]] || return 0
    detected_major="$(suricata_major || true)"
    if [[ -z "$detected_major" || "$detected_major" -lt "$minimum_major" ]]; then
        print_apt_suricata_policy
        cat >&2 <<ERR
Suricata major version ${minimum_major}+ is required, but installed version is:
  $(suricata -V 2>/dev/null | head -1 || printf 'not installed')

For Ubuntu/Noble install v8 through the OISF stable PPA:
  sudo add-apt-repository -y ppa:oisf/suricata-stable
  sudo apt-get update
  sudo apt-get purge -y suricata-update
  sudo apt-get install -y --only-upgrade suricata

If Ubuntu keeps the distribution package, rerun this installer with:
  sudo bash scripts/install.sh --role icap --config deployment.env --install-suricata-repo --purge-old-suricata --reinstall-suricata --setup-flowbus-lab
ERR
        die "Suricata ${minimum_major}.x requirement not met"
    fi
}

install_suricata_ppa() {
    log "Step 1a/11 — enable OISF Suricata stable repository"
    apt-get install -y ca-certificates curl gnupg lsb-release software-properties-common >/dev/null
    if command -v add-apt-repository >/dev/null 2>&1; then
        add-apt-repository -y ppa:oisf/suricata-stable || warn "Suricata PPA could not be added"
    else
        warn "add-apt-repository is unavailable; cannot add ppa:oisf/suricata-stable"
    fi
    apt-get update -qq
    print_apt_suricata_policy
}

run_purge_helper() {
    local helper="$ROOT_DIR/scripts/purge-pathb-runtime.sh"
    if [[ -x "$helper" ]]; then
        bash "$helper" --role icap --purge-packages
        return 0
    fi
    warn "purge helper not found; falling back to internal Suricata purge"
    systemctl disable --now suricata.service icap-suricata-engine.service icap-suricata-server.service 2>/dev/null || true
    pkill -TERM -x suricata 2>/dev/null || true
    purge_known_package_best_effort suricata-update
    purge_known_package_best_effort suricata
    purge_known_package_best_effort oinkmaster
    purge_known_package_best_effort snort-rules-default
    repair_dpkg_state_best_effort
    apt-get autoremove -y || true
}

purge_suricata_package_if_requested() {
    if [[ "$PURGE_OLD_SURICATA" != "1" ]]; then
        return 0
    fi
    log "Step 1b/11 — robust purge of old Suricata/Path-B ICAP runtime"
    run_purge_helper
}

install_packages() {
    log "Step 1/11 — install packages"
    export DEBIAN_FRONTEND=noninteractive
    systemctl stop icap-suricata-server.service icap-suricata-engine.service suricata.service 2>/dev/null || true
    apt-get update -qq
    apt-get install -y ca-certificates curl gnupg lsb-release software-properties-common >/dev/null || true

    if [[ "$INSTALL_REPO" == "1" ]]; then
        install_suricata_ppa
        if [[ -z "$SURICATA_MIN_MAJOR" || "$SURICATA_MIN_MAJOR" == "0" ]]; then
            SURICATA_MIN_MAJOR="8"
        fi
    fi

    purge_suricata_package_if_requested

    if [[ "$INSTALL_REPO" == "1" ]]; then
        remove_suricata_update_conflict
    fi

    install_policy_rcd_guard
    if [[ "$REINSTALL_SURICATA" == "1" ]]; then
        if ! install_runtime_packages_with_repair "1"; then
            remove_policy_rcd_guard
            die "Suricata runtime package installation failed"
        fi
    else
        if ! install_runtime_packages_with_repair "0"; then
            remove_policy_rcd_guard
            die "Suricata runtime package installation failed"
        fi
    fi
    remove_policy_rcd_guard

    if [[ "$INSTALL_REPO" == "1" ]]; then
        remove_suricata_update_conflict
        apt-get install -y --only-upgrade suricata >/dev/null 2>&1 || true
    fi

    disable_default_suricata_service 2>/dev/null || true
    command -v suricata >/dev/null 2>&1 || die "suricata is not installed"
    command -v python3 >/dev/null 2>&1 || die "python3 is not installed"
    log "Suricata: $(suricata -V 2>/dev/null | head -1)"
    require_suricata_major "$SURICATA_MIN_MAJOR"
}

create_users() {
    log "Step 2/11 — system users"
    id suricata >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin suricata
    id icap-suricata >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin icap-suricata
    usermod -aG suricata icap-suricata 2>/dev/null || true
    usermod -aG icap-suricata suricata 2>/dev/null || true
    usermod -aG adm icap-suricata 2>/dev/null || true
}

create_dirs() {
    log "Step 3/11 — directories"
    install -d -m 0755 "$ETC_SURI" "$ETC_SURI/rules" "$ETC_ICAP" "$LIB_DIR" /etc/nftables.d "$CERT_EXPORT_DIR"
    install -d -m 0750 -o suricata -g suricata "$LOG_SURI" /var/lib/suricata-icap
    install -d -m 0750 -o icap-suricata -g icap-suricata "$LOG_ICAP"
    install -d -m 2770 -o suricata -g icap-suricata "$RUN_SURI"
}

env_quote() {
    local value="${1-}"
    value="${value//\'/\'\\\'\'}"
    printf "'%s'" "$value"
}

write_runtime_env() {
    cat > "$ETC_ICAP/icap-server.env" <<CONF
ICAP_BIND=${ICAP_BIND}
ICAP_PORT=${ICAP_PORT}
HEALTH_BIND=${HEALTH_BIND}
HEALTH_PORT=${HEALTH_PORT}
ICAP_WORKERS=${ICAP_WORKERS}
ALLOWED_CLIENTS=${ALLOWED_CLIENTS}
FAIL_CLOSED=${FAIL_CLOSED}
WAIT_TIMEOUT_MS=${WAIT_TIMEOUT_MS}
REQMOD_WAIT_TIMEOUT_MS=${REQMOD_WAIT_TIMEOUT_MS}
RESPMOD_WAIT_TIMEOUT_MS=${RESPMOD_WAIT_TIMEOUT_MS}
MAX_REQUEST_BYTES=${MAX_REQUEST_BYTES}
ICAP_READ_TIMEOUT_S=${ICAP_READ_TIMEOUT_S}
ANALYSIS_BACKEND=${ANALYSIS_BACKEND}
EVE_PATH=${EVE_PATH}
EVE_EVENT_INDEX_ENABLED=${EVE_EVENT_INDEX_ENABLED}
EVE_EVENT_POLL_S=${EVE_EVENT_POLL_S}
EVE_EVENT_INDEX_MAX_EVENTS=${EVE_EVENT_INDEX_MAX_EVENTS}
FLOWBUS_CLIENT_IFACE=${FLOWBUS_CLIENT_IFACE}
FLOWBUS_SERVER_IFACE=${FLOWBUS_SERVER_IFACE}
FLOWBUS_ENGINE_CONCURRENCY=${FLOWBUS_ENGINE_CONCURRENCY}
FLOWBUS_EGRESS_PROBE=${FLOWBUS_EGRESS_PROBE}
FLOWBUS_EGRESS_GRACE_MS=${FLOWBUS_EGRESS_GRACE_MS}
FLOWBUS_NO_EGRESS_POLICY=${FLOWBUS_NO_EGRESS_POLICY}
FLOWBUS_EGRESS_ACCEPT_METHODS=${FLOWBUS_EGRESS_ACCEPT_METHODS}
FLOWBUS_TX_MODE=${FLOWBUS_TX_MODE}
FLOWBUS_CLIENT_NS=${FLOWBUS_CLIENT_NS}
FLOWBUS_SERVER_NS=${FLOWBUS_SERVER_NS}
FLOWBUS_CLIENT_NS_IFACE=${FLOWBUS_CLIENT_NS_IFACE}
FLOWBUS_SERVER_NS_IFACE=${FLOWBUS_SERVER_NS_IFACE}
FLOWBUS_SIMULATION_FALLBACK=${FLOWBUS_SIMULATION_FALLBACK}
FLOWBUS_INTER_PACKET_SLEEP_US=${FLOWBUS_INTER_PACKET_SLEEP_US}
SURICATA_ENGINE_SCHEDULER=${SURICATA_ENGINE_SCHEDULER}
SURICATA_ENGINE_POOL=$(env_quote "${SURICATA_ENGINE_POOL}")
ICAP_PREVIEW_ENABLE=${ICAP_PREVIEW_ENABLE}
ICAP_PREVIEW_SIZE=${ICAP_PREVIEW_SIZE}
RESPMOD_ENABLED=${RESPMOD_ENABLED}
RESPMOD_PREVIEW_SCAN=${RESPMOD_PREVIEW_SCAN}
RESPMOD_MAX_SCAN_BYTES=${RESPMOD_MAX_SCAN_BYTES}
RESPMOD_SKIP_COMPRESSED=${RESPMOD_SKIP_COMPRESSED}
RESPMOD_SCAN_ALL_CONTENT_TYPES=${RESPMOD_SCAN_ALL_CONTENT_TYPES}
RESPMOD_SCAN_SMALL_BODIES_BYTES=${RESPMOD_SCAN_SMALL_BODIES_BYTES}
RESPMOD_FORCE_SCAN_MARKERS=${RESPMOD_FORCE_SCAN_MARKERS}
BLOCK_SID_RANGES=${BLOCK_SID_RANGES}
BLOCK_ON_ANY_ALERT=${BLOCK_ON_ANY_ALERT}
LOG_PATH=${LOG_PATH}
LOG_CLIENT_ABORTS=${LOG_CLIENT_ABORTS}
LOG_INCOMPLETE_READS=${LOG_INCOMPLETE_READS}
LOG_MONITOR_ALERTS=${LOG_MONITOR_ALERTS}
REQMOD_STATIC_BYPASS_ENABLED=${REQMOD_STATIC_BYPASS_ENABLED}
REQMOD_STATIC_BYPASS_EXTENSIONS=${REQMOD_STATIC_BYPASS_EXTENSIONS}
REQMOD_STATIC_BYPASS_LOG_SAMPLE_RATE=${REQMOD_STATIC_BYPASS_LOG_SAMPLE_RATE}
LATENCY_SAMPLE_EVERY=${LATENCY_SAMPLE_EVERY}
SLOW_REQUEST_LOG_MS=${SLOW_REQUEST_LOG_MS}
CONF
    chown icap-suricata:icap-suricata "$ETC_ICAP/icap-server.env"
    chmod 0640 "$ETC_ICAP/icap-server.env"
}

deploy_configs() {
    log "Step 4/11 — deploy configurations"
    install -m 0644 "$CONFIG_DIR/suricata-icap.yaml" "$ETC_SURI/suricata-icap.yaml"
    install -m 0644 "$RULES_DIR/icap-cleartext.rules" "$ETC_SURI/rules/icap-cleartext.rules"
    cat > "$ETC_SURI/threshold.config" <<'CONF'
# Path-B v8.0 threshold.config
CONF
    write_runtime_env
    for py in "$SRC_DIR"/*.py; do install -m 0755 "$py" "$LIB_DIR/$(basename "$py")"; done
    python3 -m py_compile "$LIB_DIR"/*.py
}

validate_suricata() {
    log "Step 5/11 — validate Suricata configuration"
    # Suricata -T validates YAML/rules. Do not combine -T with a live capture
    # run mode here: some Suricata 8 package builds treat test-mode + capture-mode
    # as conflicting modes. The service itself starts with --af-packet later.
    if ! suricata -T -c "$ETC_SURI/suricata-icap.yaml" -l "$LOG_SURI" >/tmp/pathb-suricata-icap-test.log 2>&1; then
        tail -n 160 /tmp/pathb-suricata-icap-test.log >&2 || true
        die "suricata -T failed"
    fi
    chown -R suricata:suricata "$LOG_SURI" /var/lib/suricata-icap
}

disable_default_suricata_service() {
    # The distribution unit reads /etc/suricata/suricata.yaml and may try eth0.
    # Path-B v8 runs Suricata only through icap-suricata-engine.service.
    systemctl disable --now suricata.service 2>/dev/null || true
    systemctl mask suricata.service 2>/dev/null || true
    systemctl reset-failed suricata.service 2>/dev/null || true
}

deploy_units() {
    log "Step 6/11 — systemd units"
    install -m 0644 "$CONFIG_DIR/icap-suricata-engine.service" /etc/systemd/system/icap-suricata-engine.service
    install -m 0644 "$CONFIG_DIR/icap-suricata-server.service" /etc/systemd/system/icap-suricata-server.service
    systemctl daemon-reload
    disable_default_suricata_service
}

deploy_firewall() {
    log "Step 7/11 — nftables ICAP VM firewall"
    if ! is_true "$ENABLE_FIREWALL"; then warn "ENABLE_FIREWALL=0 — nftables will not be managed"; return 0; fi
    local tmp
    tmp="$(mktemp)"
    sed -e "s|__MGMT_IF__|${MGMT_IF}|g" -e "s|__ALLOWED_CIDR__|${ALLOWED_CIDR}|g" -e "s|__ICAP_PORT__|${ICAP_PORT}|g" -e "s|__HEALTH_PORT__|${HEALTH_PORT}|g" "$CONFIG_DIR/icap-suricata.nft" > "$tmp"
    install -m 0644 "$tmp" "$NFT_INCLUDE"
    rm -f "$tmp"
    cat > /etc/nftables.conf <<EOF
#!/usr/sbin/nft -f
flush ruleset
include "$NFT_INCLUDE"
EOF
    nft -c -f /etc/nftables.conf || die "nftables syntax error"
    systemctl enable --now nftables
    nft -f /etc/nftables.conf
}

setup_flowbus_lab() {
    log "Step 8/11 — FlowBus virtual endpoints"
    if ! is_true "$SETUP_FLOWBUS_LAB"; then warn "SETUP_FLOWBUS_LAB=0 — virtual endpoints not touched"; return 0; fi
    bash "$SCRIPT_DIR/setup-flowbus-lab.sh" up \
        --suri-client-if "$FLOWBUS_CLIENT_IFACE" \
        --suri-server-if "$FLOWBUS_SERVER_IFACE" \
        --client-ns "$FLOWBUS_CLIENT_NS" \
        --server-ns "$FLOWBUS_SERVER_NS" \
        --client-if "$FLOWBUS_CLIENT_NS_IFACE" \
        --server-if "$FLOWBUS_SERVER_NS_IFACE"
}

print_service_diagnostics() {
    local unit="$1"
    systemctl status "$unit" --no-pager >&2 || true
    journalctl -u "$unit" -n 120 --no-pager >&2 || true
    if [[ "$unit" == "icap-suricata-engine.service" ]]; then tail -n 120 "$LOG_SURI/suricata.log" >&2 2>/dev/null || true; fi
}

start_services() {
    log "Step 9/11 — start services"
    systemctl stop icap-suricata-server.service icap-suricata-engine.service suricata.service 2>/dev/null || true
    disable_default_suricata_service
    pkill -TERM -f 'suricata.*suricata-icap.yaml' 2>/dev/null || true
    sleep 1
    systemctl reset-failed icap-suricata-server.service icap-suricata-engine.service suricata.service 2>/dev/null || true
    rm -f "$RUN_SURI/suricata-cmd.socket" "$RUN_SURI/suricata-icap.pid"
    chown -R suricata:suricata "$LOG_SURI" /var/lib/suricata-icap
    chown -R icap-suricata:icap-suricata "$LOG_ICAP"
    chown -R suricata:icap-suricata "$RUN_SURI"
    systemctl daemon-reload
    systemctl enable icap-suricata-engine.service >/dev/null
    if ! systemctl start icap-suricata-engine.service; then print_service_diagnostics icap-suricata-engine.service; die "icap-suricata-engine Start failed"; fi
    systemctl enable icap-suricata-server.service >/dev/null
    if ! systemctl start icap-suricata-server.service; then print_service_diagnostics icap-suricata-server.service; die "icap-suricata-server Start failed"; fi
    sleep 2
    systemctl is-active --quiet icap-suricata-engine.service || { print_service_diagnostics icap-suricata-engine.service; die "icap-suricata-engine inactive"; }
    systemctl is-active --quiet icap-suricata-server.service || { print_service_diagnostics icap-suricata-server.service; die "icap-suricata-server inactive"; }
}

icap_options_host() { if [[ "$ICAP_BIND" == "0.0.0.0" ]]; then printf '127.0.0.1'; else printf '%s' "$ICAP_BIND"; fi; }
health_check_host() { if [[ "$HEALTH_BIND" == "0.0.0.0" ]]; then printf '127.0.0.1'; else printf '%s' "$HEALTH_BIND"; fi; }

smoke_test() {
    log "Step 10/11 — smoke test"
    local opt_host health_host
    opt_host="$(icap_options_host)"
    health_host="$(health_check_host)"
    if command -v nc >/dev/null 2>&1; then
        printf 'OPTIONS icap://%s:%s/options ICAP/1.0\r\nHost: %s\r\nEncapsulated: null-body=0\r\n\r\n' "$opt_host" "$ICAP_PORT" "$opt_host" | timeout 8 nc -q 1 "$opt_host" "$ICAP_PORT" | grep -q 'ICAP/1.0 200' || die "ICAP OPTIONS Test failed"
    fi
    curl -fsS "http://${health_host}:${HEALTH_PORT}/healthz" | grep -q '"healthy":true' || die "Healthcheck failed"
}

export_artifacts() {
    install -d -m 0755 "$CERT_EXPORT_DIR"
    cat > "$CERT_EXPORT_DIR/README.txt" <<CONF
Path-B v8.0 Suricata/ICAP FlowBus VM

ICAP Endpoint:
  icap://${ICAP_BIND}:${ICAP_PORT}/reqmod
  icap://${ICAP_BIND}:${ICAP_PORT}/respmod
Health:
  http://${HEALTH_BIND}:${HEALTH_PORT}/healthz
FlowBus:
  ${FLOWBUS_CLIENT_IFACE} <-> ${FLOWBUS_SERVER_IFACE}
CONF
}

final_notes() {
    log "Step 11/11 — installation completed"
    cat <<EOF

Path-B ICAP/Suricata VM v8.0 FlowBus is ready.

Endpoint:
  icap://${ICAP_BIND}:${ICAP_PORT}/reqmod
  icap://${ICAP_BIND}:${ICAP_PORT}/respmod
  http://${HEALTH_BIND}:${HEALTH_PORT}/healthz

Important files:
  /etc/icap-suricata/icap-server.env
  /etc/suricata-icap/suricata-icap.yaml
  /etc/suricata-icap/rules/icap-cleartext.rules

Verify:
  sudo bash $SCRIPT_DIR/verify-icap-suricata.sh --env ${ENV_FILE:-/etc/icap-suricata/icap-server.env}
  sudo journalctl -u icap-suricata-server -f
  sudo tail -F /var/log/suricata-icap/eve.json
EOF
}

uninstall_all() {
    log "Uninstall"
    systemctl disable --now icap-suricata-server.service icap-suricata-engine.service 2>/dev/null || true
    rm -f /etc/systemd/system/icap-suricata-server.service /etc/systemd/system/icap-suricata-engine.service
    rm -f "$NFT_INCLUDE"
    bash "$SCRIPT_DIR/setup-flowbus-lab.sh" down >/dev/null 2>&1 || true
    systemctl daemon-reload
    warn "Configuration and logs are kept: $ETC_ICAP $ETC_SURI $LOG_ICAP $LOG_SURI"
}

derive_config
case "$ACTION" in
    install)
        install_packages
        create_users
        create_dirs
        deploy_configs
        setup_flowbus_lab
        validate_suricata
        deploy_units
        deploy_firewall
        start_services
        smoke_test
        export_artifacts
        final_notes
        ;;
    uninstall) uninstall_all ;;
    *) die "invalid action: $ACTION" ;;
esac
