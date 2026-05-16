# Path-B v8.0-beta1-r3 LAN-Lab Runbook

Dieses Runbook korrigiert den ersten Beta-Testcandidate-Lauf für das LAN:

- Proxy-VM: `192.168.0.232`
- ICAP/Suricata-VM: `192.168.0.236`
- Gateway/DNS: `192.168.0.12`
- Test-Client: `192.168.0.233`

## Was wird virtuell aufgebaut?

`init-config.sh` erzeugt nur `deployment.env`; es erstellt keine VM.

Der ICAP-Installer baut bei `SETUP_FLOWBUS_LAB=1` lokal auf der ICAP/Suricata-VM eine Linux-Netzwerk-Lab-Topologie aus zwei Network-Namespaces und zwei veth-Paaren auf:

```text
pbfb-client:pbfb_a0
  <-> host:pbfb_suri_a
      Suricata AF_PACKET IPS
  <-> host:pbfb_suri_b
      <-> pbfb-server:pbfb_b0
```

Diese Topologie ist nur der FlowBus-Live-Testpfad für synthetische Klartext-HTTP-Flows. Sie ersetzt keine Proxmox-/KVM-VM und verändert nicht die produktiven LAN-IP-Adressen der VMs.

## Gemeinsame Konfiguration erzeugen

Auf beiden Systemen muss dieselbe `deployment.env` liegen. Entweder auf einem System erzeugen und kopieren oder auf beiden identisch ausführen:

```bash
cd ~/path-b-external-suricata-ips_v8.0-beta1-r3
bash scripts/init-config.sh \
  --proxy-ip 192.168.0.232 \
  --icap-ip 192.168.0.236 \
  --gateway-ip 192.168.0.12 \
  --client-ip 192.168.0.233 \
  --net-cidr 192.168.0.0/24 \
  --interface ens18 \
  --force
```

Wenn die Proxy-VM kein `ens18` hat, `--interface auto` verwenden oder den korrekten Namen aus `ip -br addr` setzen.

## ICAP/Suricata-VM installieren

Auf `192.168.0.236` ausführen:

```bash
cd ~/path-b-external-suricata-ips_v8.0-beta1-r3
sudo bash scripts/install.sh --role icap --config deployment.env --install-suricata-repo --setup-flowbus-lab
sudo bash scripts/verify.sh --role icap --config deployment.env
```

Wichtige Zielwerte:

```bash
ANALYSIS_BACKEND=flowbus-live
SETUP_FLOWBUS_LAB=1
FLOWBUS_CLIENT_IFACE=pbfb_suri_a
FLOWBUS_SERVER_IFACE=pbfb_suri_b
FLOWBUS_EGRESS_PROBE=0
FLOWBUS_SIMULATION_FALLBACK=0
FAIL_CLOSED=0
```

## Proxy-VM installieren

Auf `192.168.0.232` ausführen:

```bash
cd ~/path-b-external-suricata-ips_v8.0-beta1-r3
sudo bash scripts/install.sh --role proxy --config deployment.env
sudo bash scripts/verify.sh --role proxy --config deployment.env --curl-test
```

Nicht auf der ICAP/Suricata-VM ausführen.

## Test-Client

Auf `192.168.0.233`:

```bash
curl -vk -x http://192.168.0.232:3128 http://example.com/
curl -vk -x http://192.168.0.232:3128 -H 'X-Proxylab-Test: icap-suricata-trigger' http://example.com/
```

## Diagnose

ICAP/Suricata-VM:

```bash
ip -br link | grep -E 'pbfb|ens18|lo'
suricata -V
curl -s http://192.168.0.236:2345/metrics
sudo journalctl -u icap-suricata-engine -n 100 --no-pager
sudo journalctl -u icap-suricata-server -n 100 --no-pager
sudo tail -n 50 /var/log/suricata-icap/eve.json
```

Proxy-VM:

```bash
sudo squid -k parse
sudo systemctl status squid --no-pager
sudo journalctl -u squid -n 100 --no-pager
```

## Suricata Drop-Modus

v8.0-beta1-r3 verwendet für blockierende lokale Testregeln im SID-Bereich `9100500-9100999` die Rule-Action `drop`. In AF_PACKET `copy-mode: ips` kopiert Suricata gedroppte Pakete nicht auf das Gegeninterface. Path-B wertet zusätzlich EVE aus und entscheidet innerhalb der ICAP-Deadline `allow` oder `block`.
