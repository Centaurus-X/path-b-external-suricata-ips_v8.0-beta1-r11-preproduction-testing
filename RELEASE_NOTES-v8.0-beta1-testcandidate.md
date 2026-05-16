# Release Notes — Path-B v8.0-beta1-r3

This package is the first beta measurement candidate derived from v8.0-beta1-r3.

## Purpose

The candidate is intended for real lab measurements from your environment:

- Suricata 8 live AF_PACKET forwarding behavior.
- EVE `alert.action` and `verdict.action` timing.
- ICAP p50/p95/p99 latency under browser traffic.
- Block latency for EICAR and explicit test markers.
- Clean-flow allow behavior with and without egress probe.
- Multi-lane FlowBus pool behavior.

## Data needed for the next hardening step

Collect:

```bash
curl -s http://<ICAP_VM_IP>:2345/metrics
sudo journalctl -u icap-suricata-server -n 300 --no-pager
sudo journalctl -u icap-suricata-engine -n 300 --no-pager
sudo tail -n 300 /var/log/suricata-icap/eve.json
sudo ip -br link
sudo suricata -V
```

Also note the Suricata version, CPU layout, number of ICAP workers, FlowBus pool entries and whether `FLOWBUS_EGRESS_PROBE` was enabled.
