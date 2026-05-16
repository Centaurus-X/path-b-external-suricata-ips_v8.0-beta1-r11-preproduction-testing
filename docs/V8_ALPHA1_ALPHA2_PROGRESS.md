# v8.0-alpha1 and v8.0-beta1-r3 Development Progress

## alpha1 completed

- Analysis-Orchestrator introduced.
- Deadline budgets introduced.
- Unified backend verdict introduced.
- Event-driven EVE index introduced.
- FlowBus simulation backend made primary for local validation.
- Legacy file-queue backend removed from active runtime.

## alpha2 completed

- Linux AF_PACKET live helper added.
- Virtual endpoint lab script added.
- Suricata 8 AF_PACKET IPS config added.
- FlowBus lane pool added.
- ICAP installer and verifier updated.
- Documentation refreshed for v8.

## beta direction

- Validate live emit and Suricata copy/drop behavior in the lab.
- Measure EVE timing vs egress proof timing.
- Tune default deadline budgets.
- Add optional generated multi-lane systemd templates after real measurements.
