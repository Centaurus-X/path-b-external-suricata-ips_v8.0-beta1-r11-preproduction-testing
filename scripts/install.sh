#!/usr/bin/env bash
# Path-B v8.0 — central role installer.
set -euo pipefail

ROLE="auto"
CONFIG="deployment.env"
FORCE_ROLE=0
COMMON_ARGS=()
ICAP_ARGS=()
PROXY_ARGS=()
CLEAN_INSTALL=0

print_help() {
    cat <<'HELP'
Usage:
  sudo bash scripts/install.sh --role icap  --config deployment.env [--install-suricata-repo] [--setup-flowbus-lab] [--purge-old-suricata] [--reinstall-suricata] [--clean-install]
  sudo bash scripts/install.sh --role proxy --config deployment.env [--with-clamav|--no-clamav] [--purge-old-squid] [--clean-install]

Create deployment.env first:
  bash scripts/init-config.sh --proxy-ip <PROXY_IP> --icap-ip <ICAP_IP> --gateway-ip <GATEWAY_IP> --client-ip <CLIENT_IP>

Role safety:
  With an explicit role, the installer verifies that the local host owns the
  configured role IP. Use --force-role only for unusual routing/lab cases.
HELP
}

require_value() {
    local option_name="${1:-}"
    local option_value="${2:-}"
    [[ -n "$option_value" ]] || { echo "Missing value for ${option_name}" >&2; exit 2; }
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --role)
            require_value "$1" "${2:-}"
            ROLE="$2"
            shift 2
            ;;
        --config|--env)
            require_value "$1" "${2:-}"
            CONFIG="$2"
            shift 2
            ;;
        --with-clamav|--without-clamav|--no-clamav)
            PROXY_ARGS+=("$1")
            shift
            ;;
        --purge-old-squid|--purge-squid-first|--purge-proxy-packages|--reinstall-squid)
            PROXY_ARGS+=("$1")
            shift
            ;;
        --clean-install|--purge-role-first)
            CLEAN_INSTALL=1
            shift
            ;;
        --install-suricata-repo|--setup-flowbus-lab|--no-flowbus-lab|--purge-old-suricata|--purge-suricata-first|--purge-suricata-package|--reinstall-suricata|--allow-suricata-7)
            ICAP_ARGS+=("$1")
            shift
            ;;
        --suricata-min-major)
            require_value "$1" "${2:-}"
            ICAP_ARGS+=("$1" "$2")
            shift 2
            ;;
        --no-firewall)
            COMMON_ARGS+=("$1")
            shift
            ;;
        --force-role)
            FORCE_ROLE=1
            shift
            ;;
        -h|--help)
            print_help
            exit 0
            ;;
        *)
            echo "Unknown argument: $1" >&2
            exit 2
            ;;
    esac
done

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG_PATH="$CONFIG"
[[ "$CONFIG_PATH" = /* ]] || CONFIG_PATH="$ROOT_DIR/$CONFIG_PATH"
if [[ ! -r "$CONFIG_PATH" && "$CONFIG" == "deployment.env" && -r "$ROOT_DIR/deploy.env" ]]; then
    CONFIG_PATH="$ROOT_DIR/deploy.env"
fi
if [[ ! -r "$CONFIG_PATH" ]]; then
    cat >&2 <<ERR
Configuration file is not readable: $CONFIG_PATH
Create it first, for example:
  bash scripts/init-config.sh --proxy-ip <PROXY_IP> --icap-ip <ICAP_IP> --gateway-ip <GATEWAY_IP> --client-ip <CLIENT_IP>
ERR
    exit 1
fi
# shellcheck disable=SC1090
. "$CONFIG_PATH"

local_ips() {
    ip -o -4 addr show scope global 2>/dev/null | awk '{print $4}' | cut -d/ -f1
}

has_local_ip() {
    local target="${1:-}"
    local local_ip
    [[ -n "$target" ]] || return 1
    for local_ip in $(local_ips); do
        [[ "$local_ip" == "$target" ]] && return 0
    done
    return 1
}

detect_role() {
    local local_ip
    for local_ip in $(local_ips); do
        if [[ -n "${PATHB_PROXY_IP:-}" && "$local_ip" == "$PATHB_PROXY_IP" ]]; then
            printf 'proxy'
            return 0
        fi
        if [[ -n "${PATHB_SURICATA_IP:-}" && "$local_ip" == "$PATHB_SURICATA_IP" ]]; then
            printf 'icap'
            return 0
        fi
    done
    return 1
}

print_role_refusal() {
    local role_name="$1"
    local variable_name="$2"
    local expected_ip="$3"
    echo "Refusing ${role_name} install: local host does not own ${variable_name}=${expected_ip}." >&2
    echo "Local IPv4 addresses: $(local_ips | paste -sd ' ' -)" >&2
    echo "Use --force-role only if this is intentional." >&2
}

EXPECTED_ROLE="$(detect_role || true)"
if [[ "$ROLE" == "auto" ]]; then
    ROLE="$EXPECTED_ROLE"
    [[ -n "$ROLE" ]] || { echo "Role could not be detected automatically. Use --role proxy or --role icap." >&2; exit 1; }
else
    case "$ROLE" in
        icap|suricata)
            if [[ "$FORCE_ROLE" != "1" && -n "${PATHB_SURICATA_IP:-}" ]]; then
                if ! has_local_ip "$PATHB_SURICATA_IP"; then
                    print_role_refusal "ICAP" "PATHB_SURICATA_IP" "$PATHB_SURICATA_IP"
                    exit 3
                fi
            fi
            ;;
        proxy)
            if [[ "$FORCE_ROLE" != "1" && -n "${PATHB_PROXY_IP:-}" ]]; then
                if ! has_local_ip "$PATHB_PROXY_IP"; then
                    print_role_refusal "proxy" "PATHB_PROXY_IP" "$PATHB_PROXY_IP"
                    exit 3
                fi
            fi
            ;;
        *)
            echo "Invalid role: $ROLE" >&2
            exit 2
            ;;
    esac
fi

case "$ROLE" in
    icap|suricata)
        if [[ "$CLEAN_INSTALL" == "1" ]]; then
            ICAP_ARGS+=(--purge-old-suricata --reinstall-suricata)
        fi
        exec bash "$ROOT_DIR/icap-vm/scripts/install-icap-suricata.sh" --env "$CONFIG_PATH" "${COMMON_ARGS[@]}" "${ICAP_ARGS[@]}"
        ;;
    proxy)
        if [[ "$CLEAN_INSTALL" == "1" ]]; then
            PROXY_ARGS+=(--purge-old-squid --reinstall-squid)
        fi
        exec bash "$ROOT_DIR/proxy-vm/scripts/install-proxy-vm.sh" --env "$CONFIG_PATH" "${COMMON_ARGS[@]}" "${PROXY_ARGS[@]}"
        ;;
    *)
        echo "Invalid role: $ROLE" >&2
        exit 2
        ;;
esac
