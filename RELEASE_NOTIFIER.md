# Release Notifier — v8.0-beta1-r11-preproduction-testing

## Release identity

```text
Repository: path-b-external-suricata-ips_v8.0-beta1-r11-preproduction-testing
Version:    v8.0-beta1-r11-preproduction-testing
Status:     confirmed lab / preproduction testing
```

## Recommended GitHub repository description

```text
Suricata-authoritative ICAP-to-AF_PACKET FlowBus IPS architecture pattern for SSL-Bump cleartext analysis, synthetic endpoint inspection, and deterministic proxy allow/block decisions.
```

## Confirmed functional checks

```text
Proxy / Squid / SSL-Bump:           OK
ICAP OPTIONS:                       OK
Suricata 8 FlowBus live:            OK
Suricata rules_failed:              0
Normal websites:                    allowed and fast
EICAR direct URLs:                  blocked
EICAR browser indirection 308-b:    blocked
Windows client tests:               PASS
Firefox EICAR browser tests:        PASS
```

## Release assets

Recommended release assets:

- `path-b-external-suricata-ips_v8.0-beta1-r11-preproduction-testing.zip`
- `path-b-external-suricata-ips_v8.0-beta1-r11-preproduction-testing.sha256`
- `docs/assets/system-architecture-pathb-v8-r11-current.svg`
- `docs/assets/workflow-install-test-pathb-v8-r11.svg`
- `docs/assets/EICAR-TEST-FireFox.png`

## Maintainer note

The runtime code is intentionally unchanged from the confirmed r11 line. This repository package adds GitHub release documentation, assets, metadata, a minimal HTML wiki and packaging validation.
