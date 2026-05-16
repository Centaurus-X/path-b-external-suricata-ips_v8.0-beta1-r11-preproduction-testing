# Path-B v8.0-beta1-r3 Quickstart

## 1. Create deployment configuration

```bash
bash scripts/init-config.sh \
  --proxy-ip 192.168.0.232 \
  --icap-ip 192.168.0.236 \
  --gateway-ip 192.168.0.12 \
  --client-ip 192.168.0.233 \
  --net-cidr 192.168.0.0/24 \
  --interface ens18 \
  --force
```

Review:

```bash
bash scripts/show-config.sh --config deployment.env
```

## 2. Repair Suricata packaging if a previous install failed

Run this on the ICAP/Suricata VM only when `dpkg` already failed with the `/usr/bin/suricata-update` overwrite conflict:

```bash
sudo bash scripts/repair-suricata-packages.sh --install-runtime
```

This removes the standalone Ubuntu `suricata-update` package, repairs `dpkg`, and installs the OISF Suricata runtime without reintroducing the conflict.

## 3. Local simulation before touching the lab

```bash
ANALYSIS_BACKEND=flowbus-sim python3 tests/simulate-v8-performance.py
ANALYSIS_BACKEND=flowbus-sim python3 tests/simulate-v8-event-index.py
ANALYSIS_BACKEND=flowbus-sim python3 tests/simulate-v8-flowbus.py
```

Expected result: all tests print `PASS`. The throughput values are host-dependent and are not production numbers.

## 4. Install the ICAP/Suricata FlowBus VM

```bash
sudo bash scripts/install.sh \
  --role icap \
  --config deployment.env \
  --install-suricata-repo \
  --purge-old-suricata \
  --reinstall-suricata \
  --setup-flowbus-lab
```

The installer creates a lab topology:

```text
pbfb-client namespace: pbfb_a0
        <-> host interface: pbfb_suri_a
        -> Suricata AF_PACKET IPS
        -> host interface: pbfb_suri_b
        <-> pbfb-server namespace: pbfb_b0
```

Suricata sees the host-side interfaces `pbfb_suri_a` and `pbfb_suri_b`.

## 5. Install the proxy VM

```bash
sudo bash scripts/install.sh --role proxy --config deployment.env
```

## 6. Verify

```bash
sudo bash scripts/verify.sh --role icap --config deployment.env
sudo bash scripts/verify.sh --role proxy --config deployment.env --curl-test
```

Useful live checks:

```bash
suricata -V
apt-cache policy suricata
ip -br link | grep -E 'pbfb|ens18|lo'
curl -s http://192.168.0.236:2345/healthz
curl -s http://192.168.0.236:2345/metrics | egrep 'flowbus|eve_index|blocked|fail_open|fail_closed'
sudo tail -F /var/log/suricata-icap/eve.json
sudo journalctl -u icap-suricata-server -f
```

## 7. First policy smoke tests

Use the provided ICAP smoke scripts first. Then trigger:

- `X-Proxylab-Test: icap-suricata-trigger`
- response body marker `PROXYLAB-ICAP-RESPONSE-TRIGGER`
- EICAR response body marker

The stable expected behavior is: clean traffic receives ICAP `204 No Content`; block-range Suricata events receive an ICAP block page.
