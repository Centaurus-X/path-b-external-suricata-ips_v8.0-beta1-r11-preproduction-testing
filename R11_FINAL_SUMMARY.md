# Path-B v8.0-beta1-r11 — finaler Laborstatus

## Ergebnis

Der aktuelle Laborstand `v8.0-beta1-r11` ist der erste Stand, bei dem die Path-B-v8-Architektur im Testnetz vollständig plausibel und reproduzierbar funktioniert:

- Normale Webseiten werden erlaubt und laden im Browser nahezu nativ schnell.
- HTTPS SSL-Bump funktioniert mit importierter Path-B-CA.
- REQMOD und RESPMOD sind aktiv.
- Der externe ICAP-Dienst ist über `192.168.0.236:1345` erreichbar.
- Suricata 8.0.4 läuft im FlowBus-Livepfad.
- Suricata-Konfigurationstest ist erfolgreich.
- Hyperscan-Unterstützung ist vorhanden.
- Suricata meldet keine fehlgeschlagenen Regeln.
- Alle EICAR-Testpfade werden im Firefox und per PowerShell-Test geblockt.

## Getestete Zielumgebung

```text
Proxy VM:          192.168.0.232
ICAP/Suricata VM: 192.168.0.236
Gateway LAN:       192.168.0.12
Windows Client:    192.168.0.233
Interface:         ens18
Proxy-Port:        3128
Intercept-Port:    3129
ICAP-Port:         1345
Health-Port:       2345
```

## Positiver Endzustand

### Windows-Client

Die PowerShell-Tests liefern den erwarteten Zustand:

```text
Path-B EICAR test via explicit curl proxy http://192.168.0.232:3128

https://secure.eicar.org/eicar.com                       PASS blocked
https://secure.eicar.org/eicar.com.txt                   PASS blocked
https://secure.eicar.org/eicar_com.zip                   PASS blocked
https://secure.eicar.org/eicar_com2.zip                  PASS blocked
https://www.eicar.org/download/308-b/?tmstv=...          PASS blocked
```

Der Proxy-Basistest liefert:

```text
HTTP baseline test                         HTTP/1.1 200 OK
Suricata/ICAP block test                   HTTP/1.1 403 Forbidden
HTTPS SSL-Bump transport test              HTTP/1.1 200 OK
HTTPS SSL-Bump trust test                  HTTP/1.1 200 OK
```

### Firefox

Alle vier direkten EICAR-URLs wurden im Firefox blockiert:

```text
https://secure.eicar.org/eicar.com
https://secure.eicar.org/eicar.com.txt
https://secure.eicar.org/eicar_com.zip
https://secure.eicar.org/eicar_com2.zip
```

Die sichtbare Blockseite ist korrekt:

```text
Access blocked
This HTTP transaction was blocked by the external ICAP server with Suricata FlowBus backend.
Signature: PROXYLAB-ICAP EICAR download URL eicar_com2.zip raw payload
```

## Warum r11 der korrekte Stand ist

r11 entfernt die lokalen ICAP-EICAR-Heuristiken aus dem aktiven Enforcement-Pfad. Die EICAR-Erkennung erfolgt über native Suricata-Regeln im synthetischen FlowBus-Klartextpfad.

Aktive Regelgruppen:

```text
9100600  EICAR response raw payload
9100602  EICAR URL eicar.com
9100603  EICAR URL eicar.com.txt
9100604  EICAR URL eicar_com.zip
9100605  EICAR URL eicar_com2.zip
9100606  EICAR Browser-Downloadpfad /download/308-b
9100607  EICAR Response-Filename eicar_com2.zip
```

Damit werden sowohl direkte Downloads als auch der dynamische Webseiten-Downloadpfad abgedeckt.

## Bekannte operative Hinweise

- `ENABLE_CLAMAV_ICAP=0` ist im aktuellen Laborstand erwartet. ClamAV ist nicht Bestandteil der aktuellen r11-Enforcement-Kette.
- Einige Browser-DevTools-Fehler auf werbelastigen Seiten wie Heise stammen überwiegend von Drittanbieter-Adtech-, Consent- oder Tracking-Endpunkten und sind nicht automatisch Path-B-Fehler.
- Für Browser-Tests muss WinINET beziehungsweise Firefox korrekt auf `192.168.0.232:3128` zeigen.
- Der reale Browser hängt nicht direkt am FlowBus. Der Browser erhält die Entscheidung von Squid/ICAP. Suricata analysiert den von Path-B synthetisch erzeugten Klartext-Flow im FlowBus.

## Architekturstatus

```text
Client/Browser
  -> Squid Proxy mit SSL-Bump
  -> ICAP REQMOD/RESPMOD
  -> Path-B ICAP Orchestrator
  -> FlowBus netns-endpoint TX
  -> Suricata AF_PACKET IPS
  -> EVE/fast.log/Event-Korrelation
  -> ICAP allow oder HTTP 403 block
```

Der alte dateibasierte PCAP-Pfad ist nicht mehr aktiv.

## Nächste technische Optimierungsrichtung

Der aktuelle Stand funktioniert. Die nächste Optimierung ist nicht mehr EICAR-Korrektur, sondern Latenzoptimierung:

```text
- FlowBus/EVE-Wartezeiten weiter senken
- Mehrere FlowBus-Lanes über SURICATA_ENGINE_POOL testen
- CPU-Pinning für Suricata und ICAP-Orchestrator
- Regeln und EVE-Korrelation weiter beschleunigen
- Optional später ClamAV für echte Archiv-/Malwareprüfung ergänzen
```


---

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
~/path-b-external-suricata-ips_v8.0-beta1-r11/certs/proxy/pathb-windows-client-kit.zip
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


---

# Path-B v8.0-beta1-r11 — Test-Kommandos

## ICAP/Suricata-VM

### Basisstatus

```bash
suricata -V
sudo suricata -T -c /etc/suricata-icap/suricata-icap.yaml
ip -br link | grep -E 'pbfb|ens18|lo'
sudo systemctl status icap-suricata-engine icap-suricata-server --no-pager -l
```

### ICAP und Health

```bash
printf 'OPTIONS icap://192.168.0.236:1345/reqmod ICAP/1.0\r\nHost: 192.168.0.236\r\nEncapsulated: null-body=0\r\n\r\n' \
  | nc -w 3 192.168.0.236 1345

curl -s http://192.168.0.236:2345/healthz
curl -s http://192.168.0.236:2345/metrics | head -120
```

### Regeln prüfen

```bash
sudo grep -nE '9100600|9100602|9100603|9100604|9100605|9100606|9100607|EICAR' \
  /etc/suricata-icap/rules/icap-cleartext.rules
```

### Logs live beobachten

```bash
sudo journalctl -u icap-suricata-server -f
sudo journalctl -u icap-suricata-engine -f
sudo tail -F /var/log/suricata-icap/eve.json /var/log/suricata-icap/fast.log
```

### EICAR-Evidenz suchen

```bash
sudo grep -aE '9100600|9100602|9100603|9100604|9100605|9100606|9100607|EICAR|Drop' \
  /var/log/suricata-icap/fast.log \
  | tail -n 80

sudo grep -aE '9100600|9100602|9100603|9100604|9100605|9100606|9100607|EICAR' \
  /var/log/suricata-icap/eve.json \
  | tail -n 80 \
  | jq .
```

## Proxy-VM

### Squid und ICAP prüfen

```bash
sudo squid -k parse
sudo systemctl status squid --no-pager -l
sudo bash scripts/verify.sh --role proxy --config deployment.env --curl-test
```

### Expliziter Proxy-Test

```bash
curl -vk \
  -x http://192.168.0.232:3128 \
  https://example.com/ \
  -D - \
  -o /tmp/example.html
```

### EICAR Direkt-Tests über Proxy

```bash
for url in \
  https://secure.eicar.org/eicar.com \
  https://secure.eicar.org/eicar.com.txt \
  https://secure.eicar.org/eicar_com.zip \
  https://secure.eicar.org/eicar_com2.zip \
  'https://www.eicar.org/download/308-b/?tmstv=1778950314'
do
  echo "==> $url"
  curl -sk \
    -x http://192.168.0.232:3128 \
    "$url" \
    -D - \
    -o /tmp/pathb-eicar-test.out \
    | sed -n '1,20p'
done
```

Erwartung für jeden EICAR-Test:

```text
HTTP/1.1 403 Forbidden
X-Blocked-By: Proxylab-PathB-ICAP-Suricata-FlowBus
```

### Squid-Logs

```bash
sudo tail -n 200 /var/log/squid/access.log
sudo tail -n 200 /var/log/squid/cache.log

sudo grep -aEi 'ICAP|REQMOD|RESPMOD|secure.eicar|eicar|TLS|ERR_|DENIED' \
  /var/log/squid/cache.log \
  | tail -n 200
```

## Windows-Client

```powershell
.\Install-PathB-CA.ps1
.\Set-PathB-SystemProxy.ps1
.\Test-PathB-Proxy.ps1
.\Test-PathB-EICAR.ps1
```

Erwartung:

```text
HTTP baseline test:                         200 OK
Suricata/ICAP block test:                   403 Forbidden
HTTPS SSL-Bump transport test:              200 OK
HTTPS SSL-Bump trust test:                  200 OK
Alle EICAR-Tests:                           PASS blocked
```
