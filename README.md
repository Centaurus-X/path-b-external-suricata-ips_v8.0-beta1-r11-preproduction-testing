# Path-B External Suricata IPS v8.0-beta1-r11 Preproduction Testing

Suricata-authoritative ICAP-to-AF_PACKET FlowBus IPS architecture pattern for SSL-Bump cleartext analysis, synthetic endpoint inspection, and deterministic proxy allow/block decisions.

This repository is the confirmed **r11 preproduction-testing package**. Runtime code is kept identical to the confirmed r11 code line; this package adds GitHub-facing documentation, repository metadata, visual assets, a minimal HTML wiki and validation notes.

![Architecture](docs/assets/system-architecture-pathb-v8-r11-current.svg)

## Core idea

```text
Client / Browser
  -> Squid SSL-Bump proxy
  -> ICAP REQMOD / RESPMOD
  -> Path-B FlowBus Orchestrator
  -> synthetic TCP/HTTP endpoint flow
  -> Suricata 8 AF_PACKET IPS
  -> EVE/drop/policy event correlation
  -> deterministic ICAP allow/block
```

The active enforcement path is **Suricata-native**. There is no local ICAP EICAR/ZIP/URL heuristic enforcement in the r11 active path.

## Confirmed lab result

```text
Proxy / Squid / SSL-Bump:           OK
ICAP OPTIONS:                       OK
ICAP/Suricata services:             OK
Suricata 8.0.4:                     OK
Suricata -T:                        OK
Hyperscan support:                  OK
FlowBus live:                       OK
Suricata rules_failed:              0
EICAR direct URLs:                  blocked
EICAR browser indirection 308-b:    blocked
Normal websites:                    allowed and fast
```

![EICAR Firefox proof](docs/assets/EICAR-TEST-FireFox.png)

## Quick install

### ICAP/Suricata VM

```bash
bash scripts/init-config.sh \
  --proxy-ip 192.168.0.232 \
  --icap-ip 192.168.0.236 \
  --gateway-ip 192.168.0.12 \
  --client-ip 192.168.0.233 \
  --net-cidr 192.168.0.0/24 \
  --interface ens18 \
  --force

sudo bash scripts/install.sh \
  --role icap \
  --config deployment.env \
  --install-suricata-repo \
  --setup-flowbus-lab

sudo bash scripts/verify.sh \
  --role icap \
  --config /etc/icap-suricata/icap-server.env
```

### Proxy VM

```bash
bash scripts/init-config.sh \
  --proxy-ip 192.168.0.232 \
  --icap-ip 192.168.0.236 \
  --gateway-ip 192.168.0.12 \
  --client-ip 192.168.0.233 \
  --net-cidr 192.168.0.0/24 \
  --interface ens18 \
  --force

sudo bash scripts/install.sh \
  --role proxy \
  --config deployment.env

sudo bash scripts/verify.sh \
  --role proxy \
  --config deployment.env \
  --curl-test
```

### Windows client

```powershell
.\Install-PathB-CA.ps1
.\Set-PathB-SystemProxy.ps1
.\Test-PathB-Proxy.ps1
.\Test-PathB-EICAR.ps1
```

Expected result:

```text
EICAR 5/5 PASS blocked
HTTP baseline 200 OK
Suricata/ICAP block test 403 Forbidden
HTTPS SSL-Bump trust test 200 OK
```

## Visual workflow

![Install and test workflow](docs/assets/workflow-install-test-pathb-v8-r11.svg)

## Documentation map

- `DESCRIPTION.md` — GitHub-facing description with architecture, workflow and proof-of-concept output.
- `docs/INSTALLER_TUTORIAL_R11.md` — step-by-step installation tutorial for external systems.
- `docs/TEST_COMMANDS_R11.md` — test commands, log commands, metrics and EICAR checks.
- `docs/WORKFLOW_R11.md` — operational workflow.
- `docs/ARCHITECTURE_R11.md` — current architecture.
- `docs/wiki-html/index.html` — minimal professional HTML wiki.
- `RELEASE_NOTIFIER.md` — release status, checks and maintainer notes.
- `SECURITY.md` — security boundaries and reporting guidance.
- `LICENSE.md` — source-available lab license.

## Repository status

This is a **preproduction-testing lab package**, not a production security gateway. TLS inspection and malware/security filtering can have legal, organizational and privacy implications. Use only in an authorized lab or approved controlled environment.
