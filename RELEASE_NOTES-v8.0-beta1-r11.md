# Release Notes — v8.0-beta1-r11

r11 ist ein minimal-invasiver Suricata-native Patch für den alternativen
EICAR-Browserdownload von `eicar_com2.zip`.

## Änderungen

- Neue Suricata-Raw-Payload-Regel `sid:9100606` für `/download/308-b` auf `eicar.org`.
- Neue Suricata-Raw-Payload-Regel `sid:9100607` für `eicar_com2.zip` in Response-Headern.
- Keine lokale ICAP-EICAR-Heuristik im aktiven Enforcement-Pfad.
- Windows-EICAR-Test prüft zusätzlich `https://www.eicar.org/download/308-b/?tmstv=1778950314`.
- Simulationstest prüft direkte URL, Browser-Indirection, Body-Marker, Response-Filename und Clean-Allow.

## Erwarteter Zustand

- Normale Webseiten: allow.
- Direkte EICAR-URLs: block.
- Browser-Indirection für `eicar_com2.zip`: block.
- `rules_failed`: 0.
- Proxy-/ICAP-Verifikation: PASS.
