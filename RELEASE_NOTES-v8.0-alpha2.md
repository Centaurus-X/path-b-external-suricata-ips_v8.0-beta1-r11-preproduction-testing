# Release Notes — Path-B v8.0-beta1-r3

## Goal

v8.0-beta1-r3 adds the first Linux live FlowBus lab path on top of alpha1.

## Implemented

- Suricata 8 AF_PACKET IPS configuration template.
- `setup-flowbus-lab.sh` for two virtual endpoints and two Suricata-facing host interfaces.
- `flowbus-live` backend using Linux AF_PACKET raw sockets.
- Optional egress proof with `FLOWBUS_EGRESS_PROBE=1`.
- FlowBus lane pool using `SURICATA_ENGINE_POOL` with interface pairs instead of file queues.
- ICAP/Suricata installer for the FlowBus runtime.
- Verification script that checks interfaces, health, metrics and simulated policy block.
- Updated quickstart, architecture, operations, performance and beta test documentation.

## Current limits

- Local packaging tests can validate syntax and simulation only.
- Real packet forwarding, Suricata inline drops and egress proof require a privileged Linux lab.
- Multi-lane live scaling requires independent interface pairs and normally one Suricata service instance per lane.
- For first lab runs keep `FAIL_CLOSED=0`; use `FLOWBUS_EGRESS_PROBE=1` only after the base live path is stable.
