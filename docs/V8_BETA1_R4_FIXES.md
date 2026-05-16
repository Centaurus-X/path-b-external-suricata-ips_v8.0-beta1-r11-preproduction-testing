# Path-B v8.0-beta1-r4 — Diagnose und Korrekturen

## Aktueller Zustand aus dem Lab-Log

Der ursprüngliche Paketkonflikt ist nach der r3-Reparatur grundsätzlich gelöst:

```text
suricata: 1:8.0.4-0ubuntu0 installiert
suricata-update: nicht installiert
/usr/bin/suricata-update gehört zu Paket suricata
pbfb_suri_a und pbfb_suri_b existieren
```

Danach blieben jedoch zwei unabhängige Runtime-Fehler:

```text
icap-suricata-engine.service:
  Error: suricata: more than one run mode has been specified

icap-suricata-server.service:
  Failed to set up mount namespacing: /run/suricata-icap: No such file or directory
  status=226/NAMESPACE
```

Zusätzlich versuchte die Distributionseinheit `suricata.service` noch, mit der Default-Konfiguration auf `eth0` zu starten. Das ist für Path-B v8 falsch, weil Path-B Suricata über `icap-suricata-engine.service` und die FlowBus-Interfaces `pbfb_suri_a/pbfb_suri_b` startet.

## Root Cause

### 1. Paketkonflikt beim Upgrade Suricata 7 -> OISF Suricata 8

Ubuntu/Noble hatte ein separates Paket `suricata-update`, während das OISF-Suricata-8-Paket `/usr/bin/suricata-update` im Paket `suricata` bereitstellt. Beim direkten Upgrade konnte `dpkg` die Datei nicht überschreiben.

### 2. Distributionseinheit `suricata.service`

Das Paket installiert eine normale `suricata.service`, die die Distribution-Konfiguration verwendet. In deinem Lab versuchte diese Unit `eth0` zu öffnen. Auf der ICAP-VM heißt das reale LAN-Interface aber `ens18`, und Path-B nutzt zusätzlich `pbfb_suri_a/pbfb_suri_b`.

### 3. Suricata Engine Unit

Die r3-Engine-Unit verwendete neben `--af-packet` zusätzlich eine Command-Socket-CLI-Option. In Suricata 8 kann diese Kombination als zweiter Modus interpretiert werden. r4 konfiguriert die Unix-Command-Socket-Funktion nur noch über `suricata-icap.yaml`.

### 4. ICAP Server Unit

Die r3-Server-Unit referenzierte `/run/suricata-icap` innerhalb der systemd-Namespace-Härtung, bevor der Pfad garantiert vorhanden war. Dadurch scheiterte bereits `ExecStartPre` mit `226/NAMESPACE`.

## Korrekturen in r4

### Robuster Purge

Neu:

```text
scripts/purge-pathb-runtime.sh
```

Der Purge entfernt idempotent:

```text
ICAP/Suricata:
  icap-suricata-server.service
  icap-suricata-engine.service
  FlowBus namespaces/veth links
  /etc/icap-suricata
  /etc/suricata-icap
  /usr/local/lib/icap-suricata
  /run/suricata-icap
  optional: suricata, suricata-update, oinkmaster, snort-rules-default

Proxy/Squid:
  squid.service override
  Squid CA/runtime paths
  optional: squid-openssl, squid, squid-common, squid-langpack
```

### Zentraler Clean-Install-Schalter

Neu:

```bash
--clean-install
```

Mapping:

```text
ICAP role:
  --clean-install -> --purge-old-suricata --reinstall-suricata

Proxy role:
  --clean-install -> --purge-old-squid --reinstall-squid
```

### Suricata Service Handling

Die Distributionseinheit wird nach Installation deaktiviert und maskiert:

```bash
systemctl disable --now suricata.service
systemctl mask suricata.service
```

Path-B verwendet ausschließlich:

```text
icap-suricata-engine.service
```

### Suricata Engine Start

r4 nutzt:

```text
/usr/bin/suricata -c /etc/suricata-icap/suricata-icap.yaml -l /var/log/suricata-icap --pidfile /run/suricata-icap/suricata-icap.pid --af-packet
```

Die Unix-Command-Socket-Konfiguration bleibt in YAML:

```yaml
unix-command:
  enabled: yes
  filename: /run/suricata-icap/suricata-cmd.socket
```

### ICAP Server Namespace Fix

Die Server-Unit schreibt nur noch in:

```text
/var/log/icap-suricata
/var/log/suricata-icap
```

`/run/suricata-icap` wird nicht mehr als serverseitiger `ReadWritePaths`-Eintrag verlangt.

## Empfohlene Installation

ICAP/Suricata-VM:

```bash
sudo bash scripts/install.sh \
  --role icap \
  --config deployment.env \
  --install-suricata-repo \
  --clean-install \
  --setup-flowbus-lab
```

Proxy-VM:

```bash
sudo bash scripts/install.sh \
  --role proxy \
  --config deployment.env \
  --clean-install
```

## Erwarteter Zielzustand

```text
suricata -V
  Suricata 8.x

dpkg -S /usr/bin/suricata-update
  suricata: /usr/bin/suricata-update

ip -br link
  ens18
  pbfb_suri_a
  pbfb_suri_b

systemctl status suricata.service
  masked/inactive

systemctl status icap-suricata-engine.service
  active

systemctl status icap-suricata-server.service
  active
```
