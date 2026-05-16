#!/usr/bin/env bash
# Path-B v8.0-beta1-r4 host diagnostics. Safe/read-only.
set -euo pipefail

health_candidates=(127.0.0.1 192.168.0.236)
if [[ -r deployment.env ]]; then
    # shellcheck disable=SC1091
    . deployment.env
    if [[ -n "${PATHB_SURICATA_IP:-}" ]]; then health_candidates+=("$PATHB_SURICATA_IP"); fi
    if [[ -n "${HEALTH_BIND:-}" && "$HEALTH_BIND" != "auto" && "$HEALTH_BIND" != "0.0.0.0" ]]; then health_candidates+=("$HEALTH_BIND"); fi
fi

echo "== host =="
hostname || true
date || true
echo

echo "== IPv4 addresses =="
ip -br addr || true
echo

echo "== Suricata package/version =="
if command -v suricata >/dev/null 2>&1; then
    suricata -V || true
else
    echo "suricata not found"
fi
apt-cache policy suricata 2>/dev/null || true
apt-cache policy suricata-update 2>/dev/null || true
dpkg -S /usr/bin/suricata-update 2>/dev/null || true
grep -R "oisf.*suricata" /etc/apt/sources.list /etc/apt/sources.list.d 2>/dev/null || true
echo

echo "== Path-B/Squid units =="
systemctl list-unit-files icap-suricata-engine.service icap-suricata-server.service squid.service suricata.service --no-pager 2>/dev/null || true
systemctl status icap-suricata-engine.service icap-suricata-server.service squid.service suricata.service --no-pager 2>/dev/null || true
echo

echo "== FlowBus links =="
ip -br link | grep -E "pbfb|ens18|lo" || true
echo

echo "== ICAP health candidates =="
seen=""
for host in "${health_candidates[@]}"; do
    case " $seen " in *" $host "*) continue ;; esac
    seen="$seen $host"
    curl -fsS "http://${host}:2345/healthz" 2>/dev/null && echo || true
done

echo

echo "== recent Path-B logs =="
journalctl -u icap-suricata-engine.service -n 50 --no-pager 2>/dev/null || true
journalctl -u icap-suricata-server.service -n 50 --no-pager 2>/dev/null || true
