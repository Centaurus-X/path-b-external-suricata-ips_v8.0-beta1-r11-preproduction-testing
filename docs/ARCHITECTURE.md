# Architecture — Path-B v8.0-beta1-r11

## Design principle

Squid needs a synchronous ICAP answer. Path-B can run internally with asynchronous FlowBus/EVE processing, but the ICAP-facing result remains deterministic:

```text
allow | block | fail-open | fail-closed
```

r11 is Suricata-authoritative: local ICAP marker heuristics are not part of the active enforcement path.

## Runtime path

```text
Browser / client
  -> Squid SSL-Bump
  -> ICAP REQMOD or RESPMOD
  -> Path-B ICAP server
  -> Analysis-Orchestrator
  -> FlowBus lane selection
  -> synthetic TCP/HTTP packet stream from endpoint namespace
  -> Suricata AF_PACKET IPS
  -> EVE event index + FlowBus egress proof
  -> ICAP verdict
```

## Components

| Component | Responsibility |
|---|---|
| `icap_suricata_server.py` | ICAP server, preview policy, REQMOD/RESPMOD extraction, fail policy, metrics. |
| `flowbus_orchestrator.py` | Deadline budget, engine acquisition, EVE/egress race, unified verdict. |
| `flowbus_engine_pool.py` | FlowBus lane pool, endpoint namespace metadata, concurrency accounting. |
| `virtual_flowbus.py` | Synthetic TCP/HTTP flow model and simulation backend. |
| `packet_builder.py` | Ethernet/IPv4/TCP frame construction. |
| `flowbus_live.py` | Endpoint namespace AF_PACKET emit and egress probe. |
| `eve_event_index.py` | Background EVE tailing and event-driven correlation. |
| `eve_correlator.py` | Alert predicates and policy SID correlation. |

## Live topology

```text
REQMOD path:
  pbfb-client:pbfb_a0
    -> pbfb_suri_a
    -> Suricata AF_PACKET IPS
    -> pbfb_suri_b
    -> pbfb-server:pbfb_b0

RESPMOD path:
  pbfb-server:pbfb_b0
    -> pbfb_suri_b
    -> Suricata AF_PACKET IPS
    -> pbfb_suri_a
    -> pbfb-client:pbfb_a0
```

Path-B injects synthetic frames from the virtual endpoint namespaces. Suricata is therefore positioned between two virtual network endpoints.

## Deadline model

Each inspection receives a hard budget:

```text
REQMOD_WAIT_TIMEOUT_MS / RESPMOD_WAIT_TIMEOUT_MS
  - engine acquisition
  - FlowBus build
  - endpoint emit
  - EVE/drop correlation
  - egress proof and short grace wait
  = final verdict
```

Default r11 policy:

```bash
FLOWBUS_EGRESS_PROBE=1
FLOWBUS_EGRESS_GRACE_MS=150
FLOWBUS_NO_EGRESS_POLICY=allow
```

## Why FlowBus

The old file queue model serialized too much work into file creation, command submission, queue waiting and cleanup. FlowBus uses live packets, TCP flows, inline policy and EVE events. `eve.json` remains only the event source; it is not a PCAP analysis queue.

## Suricata-native EICAR

r9 uses Suricata drop rules for EICAR:

```text
SID 9100602: request raw payload /eicar
SID 9100600: response raw payload EICAR-STANDARD-ANTIVIRUS-TEST-FILE
SID 9100601: normalized HTTP response body EICAR marker
```

This restores the desired native IPS behavior.


## Visual architecture

![Path-B r11 architecture](assets/system-architecture-pathb-v8-r11-current.svg)

## Installation and test workflow

![Path-B r11 workflow](assets/workflow-install-test-pathb-v8-r11.svg)
