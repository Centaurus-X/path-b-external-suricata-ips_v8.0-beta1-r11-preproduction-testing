# v8.0-beta1-r3 Fixes and Lab Recovery

## Root cause

The first r1 lab run exposed a central installer bug:

```text
scripts/install.sh: line 83: conditional binary operator expected
```

The cause was a Bash function call inside a `[[ ... ]]` conditional. Bash does not execute arbitrary function calls as operands inside this syntax. Because the central installer aborted before dispatching to the role-specific installer, neither the FlowBus lab interfaces nor the Suricata 8 repository upgrade were applied.

## Corrected behavior

v8.0-beta1-r3 separates role safety into plain shell control flow:

```bash
if [[ "$FORCE_ROLE" != "1" && -n "${PATHB_SURICATA_IP:-}" ]]; then
    if ! has_local_ip "$PATHB_SURICATA_IP"; then
        print_role_refusal "ICAP" "PATHB_SURICATA_IP" "$PATHB_SURICATA_IP"
        exit 3
    fi
fi
```

This allows both role installers to start correctly while still preventing accidental proxy installation on the ICAP VM and accidental ICAP installation on the proxy VM.

## Suricata 8 policy

The ICAP installer now requires Suricata major version 8 by default. If the system is still on Suricata 7, the installer prints the APT candidate policy and stops with a clear remediation command.

Recommended installation on the ICAP VM:

```bash
sudo bash scripts/install.sh \
  --role icap \
  --config deployment.env \
  --install-suricata-repo \
  --purge-old-suricata \
  --setup-flowbus-lab
```

Use `--purge-old-suricata` only on the ICAP/Suricata VM. It removes distribution Suricata packages before reinstalling from the OISF stable repository. Path-B keeps its own configuration under `/etc/suricata-icap` and `/etc/icap-suricata`.

## Expected ICAP checks

```bash
suricata -V
ip -br link | grep -E 'pbfb|ens18|lo'
sudo bash scripts/verify.sh --role icap --config deployment.env
curl -s http://192.168.0.236:2345/healthz
curl -s http://192.168.0.236:2345/metrics | head -80
```

Expected results:

```text
Suricata version 8.x
pbfb_suri_a present
pbfb_suri_b present
icap-suricata-engine active
icap-suricata-server active
```

## Expected proxy checks

```bash
sudo squid -k parse
sudo systemctl restart squid
sudo bash scripts/verify.sh --role proxy --config deployment.env --curl-test
```

If ICAP is not running yet, Squid can be active but end-to-end HTTP tests return status 500 because the configured ICAP service is essential and `bypass=off`.
