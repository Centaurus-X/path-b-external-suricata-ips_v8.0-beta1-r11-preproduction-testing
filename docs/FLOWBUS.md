# FlowBus — v8.0-beta1-r11

## Backend selection

```bash
ANALYSIS_BACKEND=flowbus-sim
ANALYSIS_BACKEND=flowbus-live
```

`flowbus-sim` is deterministic and safe for local CI. `flowbus-live` requires Linux AF_PACKET, endpoint namespaces and privileges.

## Engine pool format

r9 extends the pool format while remaining compatible with the first six r8 fields:

```text
name | client-side interface | server-side interface | eve.json path | concurrency | mode | client namespace | client namespace iface | server namespace | server namespace iface | tx mode
```

Default live lane:

```bash
SURICATA_ENGINE_POOL='fb0|pbfb_suri_a|pbfb_suri_b|/var/log/suricata-icap/eve.json|32|live|pbfb-client|pbfb_a0|pbfb-server|pbfb_b0|netns-endpoint'
```

## TX modes

```text
netns-endpoint   preferred r9 mode; emit from pbfb-client/pbfb-server endpoints
host-interface   compatibility mode; emit directly on host-side Suricata interfaces
```

## Verdict contract

The orchestrator returns:

```text
status       allow | block | fail-open | fail-closed
reason       suricata-ips-drop | suricata-ips-egress-allow | suricata-ips-no-egress | ...
backend      flowbus-sim | flowbus-live | flowbus-sim-fallback
engine       selected lane name
event        matching EVE event or synthetic no-egress evidence
egress_seen  true when the end marker reached the opposite endpoint
flow         request identity and five-tuple
timings_ms   per-stage timing fields
```

## Correlation strategy

1. `X-PathB-Request-ID` is injected only into the synthetic FlowBus copy.
2. Suricata can alert/drop on raw payload or protocol parser buffers.
3. EVE is matched by request ID when available, otherwise by Community ID and source port.
4. Policy SID ranges produce ICAP blocks.
5. Egress proof allows clean traffic without always waiting for the full EVE deadline.
6. No egress within the deadline is treated as block by default in r9.

## Clean-flow response strategy

Suricata does not provide a synchronous function callback to ICAP. r9 therefore races:

```text
Suricata block event
  vs.
FlowBus end marker seen on opposite endpoint
```

A short `FLOWBUS_EGRESS_GRACE_MS` window allows late EVE drop events to win even if the egress marker was already observed.
