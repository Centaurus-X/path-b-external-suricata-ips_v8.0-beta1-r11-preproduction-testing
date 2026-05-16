#!/usr/bin/env bash
# Path-B v8.0 FlowBus ICAP/Suricata verification
set -euo pipefail

ENV_FILE="/etc/icap-suricata/icap-server.env"
NO_PAYLOAD_TESTS=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        --env|--config) ENV_FILE="$2"; shift 2 ;;
        --no-payload-tests) NO_PAYLOAD_TESTS=1; shift ;;
        -h|--help)
            cat <<'HELP'
Usage:
  sudo bash icap-vm/scripts/verify-icap-suricata.sh --env /etc/icap-suricata/icap-server.env
  sudo bash scripts/verify.sh --role icap --config deployment.env
HELP
            exit 0 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done

[[ -r "$ENV_FILE" ]] || { echo "env file not readable: $ENV_FILE" >&2; exit 1; }
# shellcheck disable=SC1090
. "$ENV_FILE"

ok() { printf '[OK] %s\n' "$*"; }
warn() { printf '[WARN] %s\n' "$*" >&2; }
bad() { printf '[FAIL] %s\n' "$*" >&2; exit 1; }

is_auto() {
    case "${1:-}" in ""|auto|AUTO|detect|DETECT) return 0 ;; *) return 1 ;; esac
}

detect_primary_if() {
    ip -o route get 1.1.1.1 2>/dev/null | awk '{for (i=1;i<=NF;i++) if ($i=="dev") {print $(i+1); exit}}'
}

detect_ip_for_if() {
    ip -o -4 addr show dev "$1" scope global 2>/dev/null | awk '{print $4}' | head -1 | cut -d/ -f1
}

resolve_bind_ip() {
    local value="$1"
    local fallback="$2"
    local primary_if detected_ip
    if is_auto "$value"; then
        if ! is_auto "${PATHB_SURICATA_IP:-auto}"; then
            printf '%s' "$PATHB_SURICATA_IP"
            return 0
        fi
        primary_if="${PATHB_INTERFACE:-auto}"
        if is_auto "$primary_if"; then
            primary_if="$(detect_primary_if || true)"
        fi
        if [[ -n "$primary_if" ]]; then
            detected_ip="$(detect_ip_for_if "$primary_if" || true)"
            if [[ -n "$detected_ip" ]]; then
                printf '%s' "$detected_ip"
                return 0
            fi
        fi
        printf '%s' "$fallback"
        return 0
    fi
    printf '%s' "$value"
}

host_for_connect() {
    local value="$1"
    if is_auto "$value" || [[ "$value" == "0.0.0.0" || "$value" == "::" ]]; then
        printf '127.0.0.1'
    else
        printf '%s' "$value"
    fi
}

ICAP_BIND="$(resolve_bind_ip "${ICAP_BIND:-auto}" "127.0.0.1")"
ICAP_PORT="${ICAP_PORT:-1345}"
HEALTH_BIND="$(resolve_bind_ip "${HEALTH_BIND:-$ICAP_BIND}" "$ICAP_BIND")"
HEALTH_PORT="${HEALTH_PORT:-2345}"
ANALYSIS_BACKEND="${ANALYSIS_BACKEND:-flowbus-sim}"
FLOWBUS_CLIENT_IFACE="${FLOWBUS_CLIENT_IFACE:-pbfb_suri_a}"
FLOWBUS_SERVER_IFACE="${FLOWBUS_SERVER_IFACE:-pbfb_suri_b}"
EVE_PATH="${EVE_PATH:-/var/log/suricata-icap/eve.json}"

ICAP_HOST="$(host_for_connect "$ICAP_BIND")"
HEALTH_HOST="$(host_for_connect "$HEALTH_BIND")"

command -v python3 >/dev/null 2>&1 && ok "python3 present" || bad "python3 missing"
command -v curl >/dev/null 2>&1 && ok "curl present" || bad "curl missing"
command -v nc >/dev/null 2>&1 && ok "nc present" || warn "nc missing"
command -v suricata >/dev/null 2>&1 && ok "suricata present: $(suricata -V 2>/dev/null | head -1)" || warn "suricata missing"

if command -v suricata >/dev/null 2>&1; then
    if suricata --build-info 2>/dev/null | grep -qi 'Hyperscan support:[[:space:]]*yes'; then
        ok "Suricata Hyperscan support present"
    else
        warn "Suricata Hyperscan support not reported; functional correctness is OK, performance may be lower"
    fi
fi

if [[ -r /etc/suricata-icap/suricata-icap.yaml ]]; then
    SURICATA_TEST_OUTPUT="$(mktemp)"
    if suricata -T -c /etc/suricata-icap/suricata-icap.yaml >"$SURICATA_TEST_OUTPUT" 2>&1; then
        ok "suricata -T configuration test"
    else
        tail -40 "$SURICATA_TEST_OUTPUT" >&2 || true
        rm -f "$SURICATA_TEST_OUTPUT"
        bad "suricata -T configuration test failed"
    fi
    rm -f "$SURICATA_TEST_OUTPUT"
fi

if [[ -r /etc/suricata-icap/rules/icap-cleartext.rules ]]; then
    grep -q 'sid:9100606;' /etc/suricata-icap/rules/icap-cleartext.rules && ok "EICAR browser URL rule sid 9100606 present" || warn "EICAR browser URL rule sid 9100606 not present"
    grep -q 'sid:9100607;' /etc/suricata-icap/rules/icap-cleartext.rules && ok "EICAR response filename rule sid 9100607 present" || warn "EICAR response filename rule sid 9100607 not present"
fi

if [[ "$ANALYSIS_BACKEND" == "flowbus-live" ]]; then
    ip link show "$FLOWBUS_CLIENT_IFACE" >/dev/null 2>&1 && ok "FlowBus client interface exists: $FLOWBUS_CLIENT_IFACE" || bad "FlowBus client interface missing: $FLOWBUS_CLIENT_IFACE"
    ip link show "$FLOWBUS_SERVER_IFACE" >/dev/null 2>&1 && ok "FlowBus server interface exists: $FLOWBUS_SERVER_IFACE" || bad "FlowBus server interface missing: $FLOWBUS_SERVER_IFACE"
fi

[[ -r "$EVE_PATH" || -e "$EVE_PATH" ]] && ok "EVE path present/readable candidate: $EVE_PATH" || warn "EVE path not present yet: $EVE_PATH"

if systemctl list-unit-files icap-suricata-engine.service >/dev/null 2>&1; then
    systemctl is-active --quiet icap-suricata-engine.service && ok "icap-suricata-engine active" || warn "icap-suricata-engine not active"
fi
if systemctl list-unit-files icap-suricata-server.service >/dev/null 2>&1; then
    systemctl is-active --quiet icap-suricata-server.service && ok "icap-suricata-server active" || warn "icap-suricata-server not active"
fi

if command -v nc >/dev/null 2>&1; then
    ICAP_RESPONSE="$(printf 'OPTIONS icap://%s:%s/options ICAP/1.0\r\nHost: %s\r\nEncapsulated: null-body=0\r\n\r\n' "$ICAP_HOST" "$ICAP_PORT" "$ICAP_HOST" \
        | timeout 8 nc -q 1 "$ICAP_HOST" "$ICAP_PORT" 2>&1 || true)"
    if printf '%s' "$ICAP_RESPONSE" | grep -q 'ICAP/1.0 200'; then
        ok "ICAP OPTIONS ${ICAP_HOST}:${ICAP_PORT}"
    else
        bad "ICAP OPTIONS failed for ${ICAP_HOST}:${ICAP_PORT}; response=$(printf '%s' "$ICAP_RESPONSE" | tr '\n' ' ' | cut -c1-220)"
    fi
fi

HEALTH_JSON="$(curl -fsS "http://${HEALTH_HOST}:${HEALTH_PORT}/healthz" 2>/dev/null || true)"
[[ "$HEALTH_JSON" == *'"healthy":true'* ]] && ok "healthz: $HEALTH_JSON" || bad "healthz failed for ${HEALTH_HOST}:${HEALTH_PORT}: $HEALTH_JSON"

METRICS="$(curl -fsS "http://${HEALTH_HOST}:${HEALTH_PORT}/metrics" 2>/dev/null || true)"
[[ "$METRICS" == *'icap_suricata_backend_flowbus_live'* ]] && ok "metrics expose FlowBus" || bad "metrics missing FlowBus values"

if [[ -r "$EVE_PATH" ]]; then
    RULES_FAILED="$(python3 - "$EVE_PATH" <<'PY'
import json
import sys
path = sys.argv[1]
latest = None
try:
    with open(path, 'r', encoding='utf-8', errors='replace') as handle:
        for line in handle:
            if '"event_type":"stats"' not in line and '"event_type": "stats"' not in line:
                continue
            try:
                event = json.loads(line)
            except ValueError:
                continue
            latest = event
except OSError:
    latest = None
failed = 0
if latest:
    engines = latest.get('stats', {}).get('detect', {}).get('engines', []) or []
    for engine in engines:
        try:
            failed += int(engine.get('rules_failed', 0) or 0)
        except (TypeError, ValueError):
            pass
print(failed)
PY
)"
    if [[ "$RULES_FAILED" =~ ^[0-9]+$ && "$RULES_FAILED" -gt 0 ]]; then
        bad "Suricata reports rules_failed=$RULES_FAILED in latest EVE stats"
    fi
    ok "Suricata EVE latest stats report no failed rules"
fi

if [[ "$NO_PAYLOAD_TESTS" -eq 0 ]]; then
    python3 - <<'PY'
import os
import sys
root = os.getcwd()
src = os.path.join(root, "icap-vm", "src")
if os.path.isdir(src):
    sys.path.insert(0, src)
else:
    sys.path.insert(0, "/usr/local/lib/icap-suricata")
import virtual_flowbus
req = b"GET / HTTP/1.1\r\nHost: example.test\r\n\r\n"
body = b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE"
res = b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body
event, flow = virtual_flowbus.inspect_simulated("RESPMOD", "verify", req, res, "10.10.10.40", "93.184.216.34", 41000, 80)
if event is None or event.get("alert", {}).get("signature_id") != 9100600:
    raise SystemExit("FlowBus simulated EICAR verification failed")
print("[OK] local FlowBus simulated EICAR verdict")
PY
fi

ok "Path-B v8 FlowBus verification completed"
