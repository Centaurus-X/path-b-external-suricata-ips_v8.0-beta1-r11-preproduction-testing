# Quickstart — v8.0-beta1-r11

## ICAP/Suricata-VM

```bash
unzip -o path-b-external-suricata-ips_v8.0-beta1-r11.zip
cd path-b-external-suricata-ips_v8.0-beta1-r11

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
unzip -o path-b-external-suricata-ips_v8.0-beta1-r11.zip
cd path-b-external-suricata-ips_v8.0-beta1-r11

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

## Windows-Client

```powershell
.\Install-PathB-CA.ps1
.\Set-PathB-SystemProxy.ps1
.\Test-PathB-Proxy.ps1
.\Test-PathB-EICAR.ps1
```


## Full documentation

```text
docs/CURRENT_STATUS_R11_LAB_VALIDATION.md
docs/INSTALLER_TUTORIAL_R11.md
docs/TEST_COMMANDS_R11.md
docs/WORKFLOW_R11.md
docs/assets/system-architecture-pathb-v8-r11-current.svg
docs/assets/workflow-install-test-pathb-v8-r11.svg
```
