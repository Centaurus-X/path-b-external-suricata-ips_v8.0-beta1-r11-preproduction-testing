# Troubleshooting — Path-B v8.0-beta1-r3

## Health is unhealthy

Check:

```bash
sudo ip -br link | egrep 'pbfb|suri'
sudo systemctl status icap-suricata-engine.service icap-suricata-server.service --no-pager
sudo journalctl -u icap-suricata-server -n 120 --no-pager
```

For `flowbus-live`, the configured `FLOWBUS_CLIENT_IFACE` and `FLOWBUS_SERVER_IFACE` must exist.

## Suricata does not start

```bash
sudo suricata -T -c /etc/suricata-icap/suricata-icap.yaml -l /var/log/suricata-icap
sudo journalctl -u icap-suricata-engine -n 160 --no-pager
```

Common causes:

- FlowBus interfaces do not exist.
- Interfaces are down.
- duplicate AF_PACKET `cluster-id`.
- insufficient capabilities.
- unsupported Suricata package version.

## Blocks never happen

Check EVE first:

```bash
sudo tail -F /var/log/suricata-icap/eve.json
```

Then verify policy ranges:

```bash
grep BLOCK_SID_RANGES /etc/icap-suricata/icap-server.env
```

Default block range:

```text
9100500-9100999
```

## Clean traffic times out with egress probe

Disable egress proof for baseline:

```bash
FLOWBUS_EGRESS_PROBE=0
sudo systemctl restart icap-suricata-server.service
```

Then inspect both interfaces with tcpdump and verify that the synthetic request id crosses the Suricata lane.

## Too much latency

Look at:

```bash
curl -s http://<ICAP_VM_IP>:2345/metrics | egrep 'avg_flowbus|engine_inflight|eve_wait|egress_timeout'
```

If EVE wait dominates, reduce Suricata load or add a lane. If egress wait dominates, first validate forwarding without the probe.

- `docs/V8_BETA1_R3_SURICATA_PACKAGE_REPAIR.md` — Suricata 8 package conflict repair.

## r9: Suricata-native EICAR block verification

r9 does not use local ICAP EICAR safety-net enforcement. Check Suricata rules first:

```bash
sudo suricata -T -c /etc/suricata-icap/suricata-icap.yaml
sudo grep -nE '9100600|9100601|9100602|EICAR' /etc/suricata-icap/rules/icap-cleartext.rules
```

Expected active EICAR SIDs:

```text
9100602 request raw payload /eicar
9100600 response raw payload EICAR-STANDARD-ANTIVIRUS-TEST-FILE
9100601 normalized HTTP response body EICAR marker
```

If browser and curl disagree, confirm the Windows system proxy is enabled and points to the real proxy:

```powershell
.\Set-PathB-SystemProxy.ps1
.\Test-PathB-EICAR.ps1
```

Expected proxy setting:

```text
192.168.0.232:3128
```

Check FlowBus egress behavior:

```bash
curl -s http://192.168.0.236:2345/metrics | grep -E 'egress|no_egress|flowbus|blocked|alerts'
sudo journalctl -u icap-suricata-server -S "10 minutes ago" --no-pager -l | grep -E 'BLOCK|egress|suricata-ips|EICAR|910060'
sudo tail -n 500 /var/log/suricata-icap/eve.json | jq 'select(.event_type=="alert")'
```

If clean traffic is blocked after r9, the likely cause is broken endpoint egress proof. Confirm namespaces and endpoint interfaces:

```bash
ip netns list
ip -br link | grep pbfb
sudo ip netns exec pbfb-client ip -br link
sudo ip netns exec pbfb-server ip -br link
```
