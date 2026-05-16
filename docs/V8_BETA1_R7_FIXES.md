# v8.0-beta1-r7 Fixes

## Diagnose

r6 zeigte einen grundsätzlich gesunden Proxy/ICAP/FlowBus-Betrieb, aber zwei verbleibende Laborprobleme:

- Der Windows-Systemproxy-Helfer konnte noch den alten Beispielwert `10.10.10.20:3128` setzen.
- Einzelne EICAR-Varianten konnten im Browser durchgehen, wenn der lokale Response-Marker nicht im Klartext sichtbar war oder der EVE-Alert außerhalb der ICAP-Deadline eintraf.

## Umsetzung

### Windows-Client

`Set-PathB-SystemProxy.ps1` liest nun wie die anderen Client-Tools `PathB-Client-Settings.txt`. Der Installer erzeugt diese Datei im Windows-Kit mit den echten Proxy-Werten.

### EICAR Enforcement

Die ICAP-Runtime blockiert bekannte EICAR-Testfile-URLs direkt in REQMOD als Lab-Sicherheitsnetz. Zusätzlich wurde die lokale ZIP-Analyse für kleine Dateien gehärtet:

- dechunked HTTP body candidates
- ZIP offset detection
- stdlib zipfile parser
- verschachtelte ZIPs bis Default-Tiefe 3
- Begrenzung pro ZIP-Member

Suricata bleibt aktiv und liefert EVE-Evidenz, soweit das Event innerhalb der Deadline korreliert werden kann.

## Neue Metriken

```text
icap_suricata_local_reqmod_url_block_total
icap_suricata_local_zip_zipfile_scan_total
icap_suricata_local_zip_member_max_bytes
```
