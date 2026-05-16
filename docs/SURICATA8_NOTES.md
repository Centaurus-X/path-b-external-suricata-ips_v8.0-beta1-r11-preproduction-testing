# Suricata 8 Notes for Path-B v8

## Supported direction

Path-B v8 targets Suricata 8 with AF_PACKET inline inspection for the live FlowBus backend.

## IPS behavior

For Linux AF_PACKET inline mode, Suricata is configured with two interfaces and `copy-mode: ips`. In this mode Suricata can honor drop/reject rules. In tap mode, drops are not enforced.

## What Path-B receives

Path-B does not receive a direct synchronous `accept` or `drop` callback from Suricata. Suricata enforces the packet decision in the data plane. Path-B observes EVE:

- `alert.action` can indicate whether an alert was allowed or blocked.
- `verdict.action` can expose final actions such as alert/pass/drop/reject when the event includes a verdict object.

Therefore Path-B uses:

```text
EVE block event within deadline -> ICAP block
no block event within deadline -> ICAP allow or fail policy
optional egress proof -> stronger allow confirmation
```

## Pooling

`SURICATA_ENGINE_POOL` remains useful, but in v8 it represents FlowBus lanes, not file queues. Multiple lanes should use independent interface pairs and preferably independent Suricata service instances.

## r9 Suricata-authoritative EICAR policy

r9 intentionally avoids local ICAP EICAR heuristics in the active path. EICAR is handled by Suricata drop rules:

```suricata
drop tcp any any -> any any (msg:"PROXYLAB-ICAP EICAR testfile URL raw payload"; flow:established,to_server; content:"/eicar"; nocase; classtype:trojan-activity; metadata:proxylab_policy block, direction request; sid:9100602; rev:3;)

drop tcp any any -> any any (msg:"PROXYLAB-ICAP EICAR string in HTTP response raw payload"; flow:established,to_client; content:"EICAR-STANDARD-ANTIVIRUS-TEST-FILE"; classtype:trojan-activity; metadata:proxylab_policy block, direction response; sid:9100600; rev:10;)
```

The first rule blocks the public EICAR download requests before the body arrives. The second rule confirms native raw payload detection for cleartext response data.

For arbitrary compressed archives, Suricata should not be treated as a full antivirus archive scanner. Optional ClamAV integration can be added later for that purpose.
