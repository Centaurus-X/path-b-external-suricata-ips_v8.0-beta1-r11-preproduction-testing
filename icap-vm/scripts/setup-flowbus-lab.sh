#!/usr/bin/env bash
# Path-B v8.0-beta1-r3 FlowBus lab topology.
# Creates two Linux network namespaces and two host-side interfaces for
# Suricata AF_PACKET IPS copy-mode.
set -euo pipefail

ACTION="up"
CLIENT_NS="pbfb-client"
SERVER_NS="pbfb-server"
CLIENT_NS_IF="pbfb_a0"
SERVER_NS_IF="pbfb_b0"
SURI_CLIENT_IF="pbfb_suri_a"
SURI_SERVER_IF="pbfb_suri_b"
CLIENT_IP="10.254.8.10/30"
SERVER_IP="10.254.8.20/30"
MTU="1500"

while [[ $# -gt 0 ]]; do
    case "$1" in
        up|down|status) ACTION="$1"; shift ;;
        --client-ns) CLIENT_NS="$2"; shift 2 ;;
        --server-ns) SERVER_NS="$2"; shift 2 ;;
        --client-if) CLIENT_NS_IF="$2"; shift 2 ;;
        --server-if) SERVER_NS_IF="$2"; shift 2 ;;
        --suri-client-if) SURI_CLIENT_IF="$2"; shift 2 ;;
        --suri-server-if) SURI_SERVER_IF="$2"; shift 2 ;;
        --client-ip) CLIENT_IP="$2"; shift 2 ;;
        --server-ip) SERVER_IP="$2"; shift 2 ;;
        --mtu) MTU="$2"; shift 2 ;;
        -h|--help)
            cat <<'HELP'
Usage:
  sudo bash icap-vm/scripts/setup-flowbus-lab.sh up
  sudo bash icap-vm/scripts/setup-flowbus-lab.sh status
  sudo bash icap-vm/scripts/setup-flowbus-lab.sh down

Topology:
  pbfb-client:pbfb_a0 <-> host:pbfb_suri_a -- Suricata IPS -- host:pbfb_suri_b <-> pbfb-server:pbfb_b0
HELP
            exit 0 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done

[[ $EUID -eq 0 ]] || { echo "run as root" >&2; exit 1; }

iface_exists() { ip link show "$1" >/dev/null 2>&1; }
ns_exists() { ip netns list | awk '{print $1}' | grep -qx "$1"; }

run_ethtool_offload_off() {
    local ns="$1" iface="$2"
    if command -v ethtool >/dev/null 2>&1; then
        ip netns exec "$ns" ethtool -K "$iface" gro off gso off tso off lro off tx off rx off >/dev/null 2>&1 || true
    fi
}

bring_down() {
    ip netns del "$CLIENT_NS" >/dev/null 2>&1 || true
    ip netns del "$SERVER_NS" >/dev/null 2>&1 || true
    ip link del "$SURI_CLIENT_IF" >/dev/null 2>&1 || true
    ip link del "$SURI_SERVER_IF" >/dev/null 2>&1 || true
}

bring_up() {
    bring_down
    ip netns add "$CLIENT_NS"
    ip netns add "$SERVER_NS"

    ip link add "$SURI_CLIENT_IF" type veth peer name "$CLIENT_NS_IF"
    ip link set "$CLIENT_NS_IF" netns "$CLIENT_NS"
    ip link add "$SURI_SERVER_IF" type veth peer name "$SERVER_NS_IF"
    ip link set "$SERVER_NS_IF" netns "$SERVER_NS"

    ip link set "$SURI_CLIENT_IF" mtu "$MTU" up
    ip link set "$SURI_SERVER_IF" mtu "$MTU" up
    ip netns exec "$CLIENT_NS" ip link set lo up
    ip netns exec "$SERVER_NS" ip link set lo up
    ip netns exec "$CLIENT_NS" ip link set "$CLIENT_NS_IF" mtu "$MTU" up
    ip netns exec "$SERVER_NS" ip link set "$SERVER_NS_IF" mtu "$MTU" up
    ip netns exec "$CLIENT_NS" ip addr add "$CLIENT_IP" dev "$CLIENT_NS_IF"
    ip netns exec "$SERVER_NS" ip addr add "$SERVER_IP" dev "$SERVER_NS_IF"

    run_ethtool_offload_off "$CLIENT_NS" "$CLIENT_NS_IF"
    run_ethtool_offload_off "$SERVER_NS" "$SERVER_NS_IF"
    if command -v ethtool >/dev/null 2>&1; then
        ethtool -K "$SURI_CLIENT_IF" gro off gso off tso off lro off tx off rx off >/dev/null 2>&1 || true
        ethtool -K "$SURI_SERVER_IF" gro off gso off tso off lro off tx off rx off >/dev/null 2>&1 || true
    fi

    cat <<EOF
FlowBus lab topology is up.

Host Suricata interfaces:
  $SURI_CLIENT_IF <-> $SURI_SERVER_IF
Endpoint namespaces:
  $CLIENT_NS:$CLIENT_NS_IF $CLIENT_IP
  $SERVER_NS:$SERVER_NS_IF $SERVER_IP

Use these ICAP settings for live mode:
  ANALYSIS_BACKEND=flowbus-live
  FLOWBUS_CLIENT_IFACE=$SURI_CLIENT_IF
  FLOWBUS_SERVER_IFACE=$SURI_SERVER_IF
  FLOWBUS_EGRESS_PROBE=1
  FLOWBUS_NO_EGRESS_POLICY=allow
  FLOWBUS_EGRESS_ACCEPT_METHODS=REQMOD
  FLOWBUS_TX_MODE=netns-endpoint
  SURICATA_ENGINE_POOL='fb0|$SURI_CLIENT_IF|$SURI_SERVER_IF|/var/log/suricata-icap/eve.json|8|live|$CLIENT_NS|$CLIENT_NS_IF|$SERVER_NS|$SERVER_NS_IF|netns-endpoint'
EOF
}

print_status() {
    echo "Namespaces:"
    ip netns list | grep -E "^(${CLIENT_NS}|${SERVER_NS})( |$)" || true
    echo
    echo "Host interfaces:"
    ip -o link show "$SURI_CLIENT_IF" 2>/dev/null || true
    ip -o link show "$SURI_SERVER_IF" 2>/dev/null || true
    echo
    if ns_exists "$CLIENT_NS"; then ip netns exec "$CLIENT_NS" ip -o addr show; fi
    if ns_exists "$SERVER_NS"; then ip netns exec "$SERVER_NS" ip -o addr show; fi
}

case "$ACTION" in
    up) bring_up ;;
    down) bring_down ;;
    status) print_status ;;
    *) echo "invalid action: $ACTION" >&2; exit 2 ;;
esac
