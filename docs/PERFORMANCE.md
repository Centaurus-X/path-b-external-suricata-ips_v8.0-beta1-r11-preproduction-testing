# Performance Notes — Path-B v8.0-beta1-r11

## Latency budget

The hot path is:

```text
ICAP parse
  -> FlowBus build
  -> endpoint namespace emit
  -> EVE/drop correlation and egress proof race
  -> verdict
```

The removed queue model no longer spends time on per-request PCAP file creation, command submission and cleanup.

## Main tunables

| Variable | Meaning |
|---|---|
| `ICAP_WORKERS` | ICAP worker concurrency. |
| `FLOWBUS_ENGINE_CONCURRENCY` | Default lane concurrency when no explicit pool is set. |
| `SURICATA_ENGINE_POOL` | Explicit FlowBus lanes. |
| `SURICATA_ENGINE_SCHEDULER` | `least-inflight` or `round-robin`. |
| `REQMOD_WAIT_TIMEOUT_MS` | Request inspection budget. |
| `RESPMOD_WAIT_TIMEOUT_MS` | Response inspection budget. |
| `EVE_EVENT_POLL_S` | Background EVE tail interval. |
| `FLOWBUS_EGRESS_PROBE` | Enables endpoint egress proof. |
| `FLOWBUS_EGRESS_GRACE_MS` | Short wait after egress for late drop events. |
| `FLOWBUS_NO_EGRESS_POLICY` | Default `allow`; no-egress is telemetry unless explicitly set to `block` after lab validation. |
| `FLOWBUS_INTER_PACKET_SLEEP_US` | Optional spacing between injected frames. |

## Metrics

Use:

```bash
curl -s http://192.168.0.236:2345/metrics | egrep 'flowbus|eve_index|blocked|fail_open|fail_closed|egress'
```

Important metrics:

```text
icap_suricata_avg_flowbus_engine_acquire_ms
icap_suricata_avg_flowbus_build_ms
icap_suricata_avg_flowbus_emit_ms
icap_suricata_avg_flowbus_eve_wait_ms
icap_suricata_avg_flowbus_total_ms
icap_suricata_flowbus_egress_seen_total
icap_suricata_flowbus_egress_timeout_total
icap_suricata_flowbus_no_egress_block_total
icap_suricata_flowbus_engine_eve_match_total{...}
```

## Scaling path

1. Validate one endpoint lane.
2. Confirm `rules_failed=0` and Suricata `-T` success.
3. Confirm clean traffic produces egress proof.
4. Reduce unnecessary full-deadline waits through EVE/egress race.
5. Add independent FlowBus lanes.
6. Keep p95/p99 and block latency as primary optimization targets.

Risk-Scoring pre-allow is intentionally not part of r9.
