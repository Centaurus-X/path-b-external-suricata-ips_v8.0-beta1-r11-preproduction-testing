# Quickstart v8.0-beta1-r10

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
  --setup-flowbus-lab

sudo bash scripts/verify.sh \
  --role icap \
  --config /etc/icap-suricata/icap-server.env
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
  --config deployment.env

sudo bash scripts/verify.sh \
  --role proxy \
  --config deployment.env \
  --curl-test
```

## Windows Client

Aus dem Proxy-Paket `certs/proxy/pathb-windows-client-kit.zip` kopieren und ausführen:

```powershell
.\Install-PathB-CA.ps1
.\Set-PathB-SystemProxy.ps1
.\Test-PathB-Proxy.ps1
.\Test-PathB-EICAR.ps1
```

## Erwartung

```text
HTTP baseline: 200 OK
ICAP block test: 403 Forbidden
HTTPS SSL-Bump: 200 OK
EICAR: alle vier Testdateien blocked
```
