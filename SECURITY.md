# Security Policy

Path-B v8.0-beta1-r11-preproduction-testing is a controlled lab and preproduction-testing package. It is not a production security appliance.

## Supported version

```text
v8.0-beta1-r11-preproduction-testing
```

## Security model

Path-B uses Squid SSL-Bump to expose HTTP cleartext to ICAP, then uses the FlowBus path to generate synthetic endpoint TCP/HTTP flows for Suricata 8 AF_PACKET IPS inspection. The active r11 enforcement path is Suricata-native: ICAP block decisions are derived from correlated Suricata drop/policy events.

## Sensitive data

Treat these as sensitive:

- generated proxy CA keys and certificates,
- `deployment.env` and runtime env files,
- Squid access/cache logs,
- ICAP server logs,
- Suricata EVE/fast logs,
- packet captures from FlowBus interfaces,
- client IPs and inspected HTTP payloads.

Do not upload private keys, credentials, generated CA material, personal data or production logs.

## Recommended lab defaults

```bash
ANALYSIS_BACKEND=flowbus-live
FLOWBUS_EGRESS_PROBE=1
FLOWBUS_NO_EGRESS_POLICY=allow
FLOWBUS_EGRESS_ACCEPT_METHODS=REQMOD
FLOWBUS_TX_MODE=netns-endpoint
FAIL_CLOSED=0
ALLOWED_CLIENTS=<proxy-vm-ip>
```

## Reporting vulnerabilities

Report vulnerabilities privately to the project owner. Include:

- Path-B version,
- Ubuntu version,
- Squid version,
- Suricata version,
- role affected: proxy or ICAP/Suricata,
- sanitized configuration,
- sanitized logs,
- exact reproduction steps.

## Legal and compliance note

TLS inspection, malware filtering and proxy interception may require explicit approval, user notification, policy documentation and legal review. You are responsible for operating this software only in an authorized environment.
