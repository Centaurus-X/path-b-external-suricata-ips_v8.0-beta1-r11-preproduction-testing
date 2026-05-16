# Installation Guide — Path-B v8.0-beta1-r11

## Requirements

- Ubuntu 24.04 LTS lab VM recommended.
- Root privileges for installation.
- Suricata package with AF_PACKET support.
- Linux capabilities for raw packet emission.
- Isolated lab network.

## ICAP/Suricata VM

```bash
sudo bash scripts/install.sh --role icap --config deployment.env --install-suricata-repo --purge-old-suricata --reinstall-suricata --setup-flowbus-lab
```

The role wrapper calls:

```bash
icap-vm/scripts/install-icap-suricata.sh
```

## Proxy VM

```bash
sudo bash scripts/install.sh --role proxy --config deployment.env
```

## Runtime environment

The installer writes:

```text
/etc/icap-suricata/icap-server.env
/etc/suricata-icap/suricata-icap.yaml
/etc/suricata-icap/rules/icap-cleartext.rules
```

Important v8 values:

```bash
ANALYSIS_BACKEND=flowbus-live
FLOWBUS_CLIENT_IFACE=pbfb_suri_a
FLOWBUS_SERVER_IFACE=pbfb_suri_b
SURICATA_ENGINE_POOL='fb0|pbfb_suri_a|pbfb_suri_b|/var/log/suricata-icap/eve.json|32|live|pbfb-client|pbfb_a0|pbfb-server|pbfb_b0|netns-endpoint'
EVE_EVENT_INDEX_ENABLED=1
```

## Uninstall

```bash
sudo bash icap-vm/scripts/install-icap-suricata.sh --uninstall
```

Logs and configuration are intentionally kept for analysis.

- `docs/V8_BETA1_R3_SURICATA_PACKAGE_REPAIR.md` — Suricata 8 package conflict repair.


## r11 tutorial

See `docs/INSTALLER_TUTORIAL_R11.md` for the full step-by-step lab installation.

## r11 test commands

See `docs/TEST_COMMANDS_R11.md` for ICAP, Proxy, Windows, EICAR, logging, and metrics commands.

## r11 workflow

See `docs/WORKFLOW_R11.md` for the operational workflow.
