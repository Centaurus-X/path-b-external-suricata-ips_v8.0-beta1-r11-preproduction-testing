# v8.0-beta1-r3 Suricata Package Repair Diagnosis

## Observed lab failure

The ICAP/Suricata VM attempted to upgrade from Ubuntu/Noble Suricata 7.0.3 to OISF Suricata 8.0.4. The package candidate was correct, but `dpkg` stopped during unpack:

```text
dpkg: Fehler beim Bearbeiten des Archivs ... suricata_1%3a8.0.4-0ubuntu0_amd64.deb (--unpack):
 Versuch, /usr/bin/suricata-update zu überschreiben, welches auch in Paket suricata-update 1.3.0-2 ist
```

After that, Suricata stayed at 7.0.3 and FlowBus interfaces were not created because the Path-B installer never reached the FlowBus setup step.

## Root cause

There are two packaging models on the host:

1. Ubuntu distribution Suricata 7 with standalone `suricata-update` package.
2. OISF Suricata 8 package from `ppa:oisf/suricata-stable`.

The OISF Suricata 8 package wants to install `/usr/bin/suricata-update`. The standalone Ubuntu `suricata-update` package already owns the same file. This is a strict `dpkg` file ownership conflict.

## r3 remediation

The installer now performs three corrections:

```text
1. Remove standalone suricata-update before OISF Suricata 8 install.
2. Do not request standalone suricata-update in the OISF Suricata 8 install path.
3. Repair dpkg/apt state and retry installation if the first attempt fails.
```

## Manual emergency repair

On the ICAP/Suricata VM:

```bash
sudo bash scripts/repair-suricata-packages.sh --install-runtime
```

Then rerun:

```bash
sudo bash scripts/install.sh \
  --role icap \
  --config deployment.env \
  --install-suricata-repo \
  --purge-old-suricata \
  --reinstall-suricata \
  --setup-flowbus-lab
```

## Expected state after repair

```text
suricata -V                 -> Suricata 8.x
apt-cache policy suricata   -> installed 1:8.0.4-0ubuntu0 or newer from OISF PPA
ip -br link                 -> pbfb_suri_a and pbfb_suri_b exist
verify --role icap          -> ICAP OPTIONS and healthz pass
```

## Proxy impact

The proxy-side Squid configuration can be correct while the proxy verification still fails. If the ICAP service on `192.168.0.236:1345` is unavailable, Squid reports `essential ICAP service is down after an options fetch failure`, and HTTP/HTTPS tests return `500` or timeout. This is a downstream symptom, not a proxy root cause.
