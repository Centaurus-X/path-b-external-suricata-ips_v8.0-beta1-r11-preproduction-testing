# Path-B v8.0-beta1-r3 Lab Runbook

## Ziel

Dieses Release korrigiert den zentralen Installer-Wrapper. Der Fehler
`scripts/install.sh: line 83: conditional binary operator expected` wurde durch
eine Bash-Funktionsauswertung innerhalb von `[[ ... ]]` verursacht.

## Echte Lab-IP-Adressen

```text
Proxy VM:          192.168.0.232
ICAP/Suricata VM: 192.168.0.236
Gateway LAN:       192.168.0.12
Test Client:       192.168.0.233
Interface:         ens18
```

## ICAP/Suricata-VM

```bash
bash scripts/init-config.sh   --proxy-ip 192.168.0.232   --icap-ip 192.168.0.236   --gateway-ip 192.168.0.12   --client-ip 192.168.0.233   --net-cidr 192.168.0.0/24   --interface ens18   --force

sudo bash scripts/cleanup-legacy-runtime.sh

sudo bash scripts/install.sh   --role icap   --config deployment.env   --install-suricata-repo   --setup-flowbus-lab
```

Falls Suricata trotz PPA auf 7.x bleibt:

```bash
sudo bash scripts/install.sh   --role icap   --config deployment.env   --install-suricata-repo   --purge-old-suricata   --reinstall-suricata   --setup-flowbus-lab
```

## Proxy-VM

```bash
bash scripts/init-config.sh   --proxy-ip 192.168.0.232   --icap-ip 192.168.0.236   --gateway-ip 192.168.0.12   --client-ip 192.168.0.233   --net-cidr 192.168.0.0/24   --interface ens18   --force

sudo bash scripts/install.sh --role proxy --config deployment.env
```

## Prüfung

Auf der ICAP/Suricata-VM:

```bash
suricata -V
ip -br link | grep -E 'pbfb|ens18|lo'
sudo bash scripts/verify.sh --role icap --config deployment.env
curl -s http://192.168.0.236:2345/healthz
curl -s http://192.168.0.236:2345/metrics | head -80
```

Auf der Proxy-VM:

```bash
sudo squid -k parse
sudo bash scripts/verify.sh --role proxy --config deployment.env --curl-test
```
