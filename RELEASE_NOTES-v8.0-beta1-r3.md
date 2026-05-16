# Path-B v8.0-beta1-r3 Release Notes

v8.0-beta1-r3 is a corrective beta for the Ubuntu/Noble Suricata 7 -> Suricata 8 upgrade conflict seen in the lab.

## Fixed

- Fixed the `suricata-update` file ownership conflict during OISF Suricata 8 installation.
- The ICAP installer no longer requests standalone `suricata-update` when `--install-suricata-repo` is used.
- The ICAP installer removes the standalone Ubuntu `suricata-update` package before installing Suricata 8 from the OISF PPA.
- Added `scripts/repair-suricata-packages.sh` for hosts already stuck in a broken `dpkg` state.
- Improved package purge logic: missing package names no longer abort the whole purge command before installed packages are removed.

## Root cause

Ubuntu/Noble may have Suricata 7 from the distribution repository and a separate `suricata-update` package installed. The OISF Suricata 8 package can provide `/usr/bin/suricata-update` itself. If the standalone Ubuntu package still owns that path, `dpkg` refuses to unpack Suricata 8.

## Recommended ICAP command

```bash
sudo bash scripts/install.sh \
  --role icap \
  --config deployment.env \
  --install-suricata-repo \
  --purge-old-suricata \
  --reinstall-suricata \
  --setup-flowbus-lab
```

## Repair command for already-broken hosts

```bash
sudo bash scripts/repair-suricata-packages.sh --install-runtime
```

Then rerun the ICAP installer.
