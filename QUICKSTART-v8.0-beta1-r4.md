# Quickstart — Path-B v8.0-beta1-r4

## ICAP/Suricata VM

```bash
unzip -o path-b-external-suricata-ips_v8.0-beta1-r4.zip
cd path-b-external-suricata-ips_v8.0-beta1-r4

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
  --clean-install \
  --setup-flowbus-lab

sudo bash scripts/verify.sh --role icap --config deployment.env
```

## Proxy VM

```bash
unzip -o path-b-external-suricata-ips_v8.0-beta1-r4.zip
cd path-b-external-suricata-ips_v8.0-beta1-r4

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
  --config deployment.env \
  --clean-install

sudo bash scripts/verify.sh --role proxy --config deployment.env --curl-test
```

## Diagnose

```bash
sudo bash scripts/diagnose-v8-host.sh | tee pathb-r4-diagnose.txt
sudo journalctl -u icap-suricata-engine -n 160 --no-pager
sudo journalctl -u icap-suricata-server -n 160 --no-pager
```
