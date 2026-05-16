# Quickstart — v8.0-beta1-r6

## ICAP/Suricata VM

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
```

## Proxy VM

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
```

## EICAR-Test

Auf dem Windows-Client oder Linux-Testclient:

```bash
curl -vk -x http://192.168.0.232:3128 https://secure.eicar.org/eicar.com.txt
curl -vk -x http://192.168.0.232:3128 https://secure.eicar.org/eicar.com
curl -vk -x http://192.168.0.232:3128 https://secure.eicar.org/eicar_com.zip
curl -vk -x http://192.168.0.232:3128 https://secure.eicar.org/eicar_com2.zip
```

Erwartung: HTTP 403 mit `X-Blocked-By: Proxylab-PathB-ICAP-Suricata-FlowBus`.

## Diagnose

```bash
curl -s http://192.168.0.236:2345/metrics | grep -E 'local_|block|respmod|flowbus'
sudo journalctl -u icap-suricata-server -n 200 --no-pager | grep -E 'LOCAL_PREFILTER|BLOCK|SLOW|ERROR'
sudo tail -n 200 /var/log/suricata-icap/eve.json | grep -E '9100600|EICAR|drop|blocked' || true
```
