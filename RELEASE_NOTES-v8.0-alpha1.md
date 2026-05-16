# Release Notes — Path-B v8.0-alpha1

## Goal

v8.0-alpha1 converts Path-B from a file-queue inspection model into a FlowBus-first orchestration model.

## Implemented

- Analysis-Orchestrator with one deterministic ICAP-facing result contract.
- Per-request deadline budgeting for REQMOD and RESPMOD.
- Unified verdict object: `allow`, `block`, `fail-open`, `fail-closed`.
- Event-driven EVE index with background tailing and condition-variable wait.
- FlowBus simulation backend with synthetic TCP/HTTP flow records.
- Request-ID correlation through `X-PathB-Request-ID` in the synthetic copy only.
- Policy simulation for EICAR, explicit block marker and monitor marker.
- Metrics for FlowBus build, emit, EVE wait and total latency.

## Removed from active runtime

- File-based packet-capture submission modules.
- Suricata command-socket file-queue backend.
- Runtime cleanup logic for per-request capture files.

## Acceptance criteria

- Local Python syntax checks pass.
- FlowBus simulation blocks EICAR and block-range policy markers.
- Monitor markers are logged but allowed.
- ICAP verdict path remains synchronous and deterministic for Squid.
