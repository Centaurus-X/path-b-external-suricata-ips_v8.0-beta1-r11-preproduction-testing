# Path-B v8.0-beta1-r7 Release Notes

## Fokus

r7 korrigiert zwei Laborbefunde aus dem r6-Testlauf:

1. Windows-Client-Systemproxy konnte noch auf den alten Beispielwert `10.10.10.20:3128` gesetzt werden, wenn `Set-PathB-SystemProxy.ps1` direkt ausgeführt wurde.
2. EICAR-Varianten, insbesondere `eicar_com2.zip`, mussten deterministisch geblockt werden, auch wenn Suricata-EVE erst nach der ICAP-Deadline eintrifft oder ZIP-Inhalte verschachtelt/chunked übertragen werden.

## Änderungen

- `Set-PathB-SystemProxy.ps1` liest jetzt `PathB-Client-Settings.txt`.
- Windows-Client-Default ist auf das aktuelle Labor `192.168.0.232:3128` gesetzt.
- Neues `Test-PathB-EICAR.ps1` prüft alle vier EICAR-URLs auf `403` und `X-Blocked-By`.
- ICAP lokaler Prefilter blockiert EICAR-Testfile-URLs bereits in REQMOD.
- ZIP-Erkennung nutzt zusätzlich `zipfile` und unterstützt verschachtelte/chunked ZIP-Kandidaten robuster.
- Neue Metriken: `local_reqmod_url_block_total`, `local_zip_zipfile_scan_total`, `local_zip_member_max_bytes`.
- Suricata-Regel SID `9100602` ergänzt EICAR-URL-Evidenz im FlowBus.

## Erwartete EICAR-Ergebnisse

Alle folgenden URLs sollen blockiert werden:

```text
https://secure.eicar.org/eicar.com
https://secure.eicar.org/eicar.com.txt
https://secure.eicar.org/eicar_com.zip
https://secure.eicar.org/eicar_com2.zip
```

