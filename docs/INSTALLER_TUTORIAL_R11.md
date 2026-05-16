# Path-B v8.0-beta1-r11 — Installer-Tutorial

Dieses Tutorial beschreibt die Installation im aktuellen Laboraufbau.

## 1. Rollen sauber trennen

```text
ICAP/Suricata VM: 192.168.0.236
Proxy VM:         192.168.0.232
Windows Client:   192.168.0.233
Gateway:          192.168.0.12
Interface:        ens18
```

Wichtig: Den ICAP-Installer nur auf der ICAP/Suricata-VM ausführen. Den Proxy-Installer nur auf der Proxy-VM ausführen.

## 2. ICAP/Suricata-VM installieren

Auf `192.168.0.236`:

```bash
cd ~
unzip -o path-b-external-suricata-ips_v8.0-beta1-r11-preproduction-testing.zip
cd path-b-external-suricata-ips_v8.0-beta1-r11-preproduction-testing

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
```

Bei beschädigten Altinstallationen kann eine saubere Neuinstallation verwendet werden:

```bash
sudo bash scripts/install.sh \
  --role icap \
  --config deployment.env \
  --install-suricata-repo \
  --clean-install \
  --setup-flowbus-lab
```

## 3. ICAP/Suricata prüfen

```bash
sudo bash scripts/verify.sh \
  --role icap \
  --config /etc/icap-suricata/icap-server.env

suricata -V
sudo suricata -T -c /etc/suricata-icap/suricata-icap.yaml
ip -br link | grep -E 'pbfb|ens18|lo'
curl -s http://192.168.0.236:2345/healthz
```

Erwartung:

```text
Suricata 8.0.4
Suricata Hyperscan support present
suricata -T configuration test OK
rules_failed=0
pbfb_suri_a vorhanden
pbfb_suri_b vorhanden
ICAP OPTIONS 192.168.0.236:1345 OK
healthz healthy=true backend=flowbus-live
```

## 4. Proxy-VM installieren

Auf `192.168.0.232`:

```bash
cd ~
unzip -o path-b-external-suricata-ips_v8.0-beta1-r11-preproduction-testing.zip
cd path-b-external-suricata-ips_v8.0-beta1-r11-preproduction-testing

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
```

Bei beschädigten Altinstallationen:

```bash
sudo bash scripts/install.sh \
  --role proxy \
  --config deployment.env \
  --clean-install
```

## 5. Proxy prüfen

```bash
sudo squid -k parse
sudo systemctl status squid --no-pager

sudo bash scripts/verify.sh \
  --role proxy \
  --config deployment.env \
  --curl-test
```

Erwartung:

```text
Squid active
Listener 192.168.0.232:3128 OK
Listener 192.168.0.232:3129 OK
ICAP OPTIONS external Suricata-VM 192.168.0.236:1345 OK
Proxy-VM Verification: PASS=25 WARN=1 FAIL=0
```

## 6. Windows-Client-Kit installieren

Das Client-Kit liegt nach Proxy-Installation hier:

```text
~/path-b-external-suricata-ips_v8.0-beta1-r11-preproduction-testing/certs/proxy/pathb-windows-client-kit.zip
```

Auf Windows entpacken und ausführen:

```powershell
.\Install-PathB-CA.ps1
.\Set-PathB-SystemProxy.ps1
.\Test-PathB-Proxy.ps1
.\Test-PathB-EICAR.ps1
```

Der Systemproxy muss zeigen auf:

```text
192.168.0.232:3128
```

## 7. Deaktivieren des Windows-Proxys

Nach den Tests:

```powershell
.\Set-PathB-SystemProxy.ps1 -Disable
```

## 8. Wichtige Runtime-Dateien

ICAP/Suricata-VM:

```text
/etc/icap-suricata/icap-server.env
/etc/suricata-icap/suricata-icap.yaml
/etc/suricata-icap/rules/icap-cleartext.rules
/var/log/icap-suricata/server.log
/var/log/suricata-icap/eve.json
/var/log/suricata-icap/fast.log
```

Proxy-VM:

```text
/etc/squid/squid.conf
/etc/squid/ssl_cert/myCA.crt
/etc/squid/ssl_cert/myCA.pem
/var/log/squid/access.log
/var/log/squid/cache.log
```
