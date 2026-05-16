# FlowBus Live Lab — v8.0-beta1-r11

## Create virtual endpoints

```bash
sudo bash icap-vm/scripts/setup-flowbus-lab.sh up
sudo bash icap-vm/scripts/setup-flowbus-lab.sh status
```

Default topology:

```text
pbfb-client:pbfb_a0
  <-> host:pbfb_suri_a
      Suricata AF_PACKET IPS
  <-> host:pbfb_suri_b
      <-> pbfb-server:pbfb_b0
```

Remove topology:

```bash
sudo bash icap-vm/scripts/setup-flowbus-lab.sh down
```

## Suricata AF_PACKET lane

The default Suricata config uses:

```yaml
af-packet:
  - interface: pbfb_suri_a
    copy-mode: ips
    copy-iface: pbfb_suri_b
  - interface: pbfb_suri_b
    copy-mode: ips
    copy-iface: pbfb_suri_a
```

Operational requirements:

```text
- both host-side interfaces exist before Suricata starts;
- both endpoint namespaces exist before the ICAP server starts;
- MTU must be compatible;
- offloading should be disabled on virtual test interfaces;
- each AF_PACKET entry needs a distinct cluster-id;
- stream.inline must be yes for inline drop behavior.
```

## r9 live profile

```bash
ANALYSIS_BACKEND=flowbus-live
FLOWBUS_EGRESS_PROBE=1
FLOWBUS_EGRESS_GRACE_MS=150
FLOWBUS_NO_EGRESS_POLICY=allow
FLOWBUS_TX_MODE=netns-endpoint
FLOWBUS_SIMULATION_FALLBACK=0
SURICATA_ENGINE_POOL='fb0|pbfb_suri_a|pbfb_suri_b|/var/log/suricata-icap/eve.json|32|live|pbfb-client|pbfb_a0|pbfb-server|pbfb_b0|netns-endpoint'
```

## First live run

```bash
sudo bash scripts/install.sh \
  --role icap \
  --config deployment.env \
  --install-suricata-repo \
  --setup-flowbus-lab

sudo bash scripts/verify.sh \
  --role icap \
  --config /etc/icap-suricata/icap-server.env
```

## What to measure

```text
ICAP total latency p50/p95/p99
FlowBus build and emit time
EVE wait time
Egress proof success rate
No-egress block count
Suricata rules_failed must be 0
Suricata drop/EVE latency for EICAR
```

## Live diagnostics

```bash
sudo systemctl status icap-suricata-engine icap-suricata-server --no-pager -l
sudo suricata -T -c /etc/suricata-icap/suricata-icap.yaml
ip netns list
ip -br link | grep pbfb
sudo ip netns exec pbfb-client ip -br link
sudo ip netns exec pbfb-server ip -br link
curl -s http://192.168.0.236:2345/metrics | grep -E 'egress|flowbus|blocked|alerts|no_egress'
```
