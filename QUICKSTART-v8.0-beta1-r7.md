# Path-B v8.0-beta1-r7 Quickstart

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

sudo systemctl restart icap-suricata-engine icap-suricata-server
sudo bash scripts/verify.sh --role icap --config /etc/icap-suricata/icap-server.env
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
sudo squid -k parse
sudo systemctl restart squid
sudo bash scripts/verify.sh --role proxy --config deployment.env --curl-test
```

## Windows-Client

Das generierte Kit vom Proxy kopieren:

```text
/path-b-external-suricata-ips_v8.0-beta1-r7/certs/proxy/pathb-windows-client-kit.zip
```

Dann ausführen:

```powershell
.\Install-PathB-CA.ps1
.\Set-PathB-SystemProxy.ps1
.\Test-PathB-Proxy.ps1
.\Test-PathB-EICAR.ps1
```

Der erwartete Proxy-Endpunkt ist:

```text
192.168.0.232:3128
```
