# Release Notes — v8.0-beta1-r4

## Purpose

This release corrects the r3 live-lab service failures and makes clean reinstall the default safe path for the current Suricata 8 FlowBus beta.

## Fixes

- Added `scripts/purge-pathb-runtime.sh` for deterministic cleanup of Path-B services, FlowBus veth links, stale runtime directories and role-specific packages.
- Added central `--clean-install` flag.
- Added ICAP clean install mapping to `--purge-old-suricata --reinstall-suricata`.
- Added Proxy clean install mapping to `--purge-old-squid --reinstall-squid`.
- Changed Suricata reinstall logic so only `suricata` is reinstalled; base packages are installed normally. This avoids apt/dpkg edge cases such as `No file name for python3:amd64` in broken states.
- Masked the distribution `suricata.service`; Path-B v8 uses `icap-suricata-engine.service` instead.
- Removed the command-line `--unix-socket=...` from the Suricata engine unit. The command socket is configured through `unix-command` in `suricata-icap.yaml`.
- Removed `/run/suricata-icap` from the ICAP server unit namespace write list to avoid `status=226/NAMESPACE` when the path does not yet exist.
- Added Suricata launch-mode validation with `suricata -T --af-packet` after FlowBus topology creation.

## Recommended commands

ICAP/Suricata VM:

```bash
sudo bash scripts/install.sh \
  --role icap \
  --config deployment.env \
  --install-suricata-repo \
  --clean-install \
  --setup-flowbus-lab
```

Proxy VM:

```bash
sudo bash scripts/install.sh \
  --role proxy \
  --config deployment.env \
  --clean-install
```
