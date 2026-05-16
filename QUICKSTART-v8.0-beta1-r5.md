# Quickstart — Path-B v8.0-beta1-r5

## ICAP/Suricata-VM 192.168.0.236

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
  --clean-install \
  --setup-flowbus-lab

sudo bash scripts/verify.sh --role icap --config deployment.env
```

## Proxy-VM 192.168.0.232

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
  --config deployment.env \
  --clean-install

sudo systemctl restart squid
sudo bash scripts/verify.sh --role proxy --config deployment.env --curl-test
```

## Client-Test

```bash
curl -v -x http://192.168.0.232:3128 http://example.com/
curl -vk -x http://192.168.0.232:3128 https://example.com/
curl -v -x http://192.168.0.232:3128 -H 'X-Proxylab-Test: icap-suricata-trigger' http://example.com/
```

Für den expliziten Proxy-Port 3128 muss die Proxy-URL `http://192.168.0.232:3128` lauten, auch wenn das Ziel selbst HTTPS ist.
