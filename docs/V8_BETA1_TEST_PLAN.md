# v8.0-beta1 Test Plan

## Phase 1 — baseline simulation

```bash
ANALYSIS_BACKEND=flowbus-sim python3 tests/simulate-v8-flowbus.py
```

Record throughput, p50, p95 and p99.

## Phase 2 — one live lane without egress probe

```bash
ANALYSIS_BACKEND=flowbus-live
FLOWBUS_EGRESS_PROBE=0
FAIL_CLOSED=0
```

Test clean traffic and policy blocks. Confirm EVE block events.

## Phase 3 — one live lane with egress probe

```bash
FLOWBUS_EGRESS_PROBE=1
```

Record allow latency and timeout rate. If timeouts increase, keep probe disabled until lane forwarding is verified with packet capture.

## Phase 4 — concurrency

Test:

```text
ICAP_WORKERS: 8, 16, 32, 64
FLOWBUS_ENGINE_CONCURRENCY: 8, 16, 32, 64
```

Track p95/p99 and block latency.

## Phase 5 — multi-lane

Create independent lane pairs and Suricata service instances. Compare:

```bash
SURICATA_ENGINE_SCHEDULER=least-inflight
SURICATA_ENGINE_SCHEDULER=round-robin
```

## Data bundle

Collect:

```bash
curl -s http://<ICAP_VM_IP>:2345/metrics
sudo tail -n 500 /var/log/suricata-icap/eve.json
sudo journalctl -u icap-suricata-server -n 500 --no-pager
sudo journalctl -u icap-suricata-engine -n 500 --no-pager
sudo suricata -V
sudo ip -br link
```
