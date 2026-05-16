# Quickstart — v8.0-beta1-r10

## ICAP/Suricata-VM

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

## Proxy-VM

```bash
bash scripts/init-config.sh \
  --proxy-ip 192.168.0.232 \
  --icap-ip 192.168.0.236 \
  --gateway-ip 192.168.0.12 \
  --client-ip 192.168.0.233 \
  --net-cidr 192.168.0.0/24 \
  --interface ens18 \
  --force

sudo bash scripts/install.sh --role proxy --config deployment.env
sudo bash scripts/verify.sh --role proxy --config deployment.env --curl-test
```

## Windows-Client

```powershell
.\Install-PathB-CA.ps1
.\Set-PathB-SystemProxy.ps1
.\Test-PathB-Proxy.ps1
.\Test-PathB-EICAR.ps1
```

## Kontrollpunkte

```bash
curl -s http://192.168.0.236:2345/metrics | grep -E 'no_egress|egress|blocked|alerts|rules'
sudo tail -n 500 /var/log/suricata-icap/eve.json | jq 'select(.event_type=="alert")'
```
