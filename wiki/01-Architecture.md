# Architecture

Path-B v8 uses a FlowBus Analysis-Orchestrator. Squid sends decrypted lab HTTP objects over ICAP. Path-B converts the object into a synthetic TCP/HTTP flow, sends it through a FlowBus lane, correlates Suricata EVE output and returns an ICAP verdict.

```text
ICAP -> Orchestrator -> FlowBus lane -> Suricata AF_PACKET IPS -> EVE -> verdict
```

Clean traffic is allowed when no block event appears before the deadline. Blocks are decided from EVE policy events. Optional egress proof can strengthen clean-flow validation.
