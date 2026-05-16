# Path-B v8.0-beta1-r6 — EICAR/RESPMOD Diagnose und Korrektur

## Ergebnis der Labordiagnose

Der v8.0-beta1-r4 Stand ist grundsätzlich funktionsfähig:

- Suricata 8.0.4 läuft.
- FlowBus Interfaces `pbfb_suri_a` und `pbfb_suri_b` existieren.
- `icap-suricata-engine` und `icap-suricata-server` sind aktiv.
- ICAP OPTIONS funktioniert.
- Squid kann HTTP/HTTPS über den externen ICAP Dienst prüfen.
- Der explizite Header-Blocktest liefert korrekt HTTP 403.

Der kritische Fehler war spezifisch im EICAR/RESPMOD Pfad: Ein echter EICAR-Download konnte trotz aktiver RESPMOD-Analyse durchgelassen werden.

## Technische Ursache

Der FlowBus Livepfad wartet synchron pro ICAP-Transaktion auf ein passendes Suricata EVE-Event. In r4/r5 korreliert Path-B Live-EVE primär über Community-ID und den synthetischen Source-Port. Das ist für viele FlowBus Events ausreichend, aber nicht deterministisch genug für sehr kleine schnelle Responses wie EICAR:

1. Die ICAP-Transaktion muss innerhalb des Squid-Deadline-Budgets `allow` oder `block` liefern.
2. Suricata schreibt EVE asynchron.
3. Der EVE-Event-Index sieht nur Events, die rechtzeitig geschrieben und korrekt korreliert wurden.
4. Kommt kein Blockevent innerhalb der Deadline, entscheidet Path-B gemäß Fail-Policy `allow`.

Dadurch kann ein Response-Body bereits an den Browser zurückgegeben werden, obwohl der FlowBus/SID-Pfad grundsätzlich funktioniert.

Zusätzlich gilt für ZIP-Downloads: Ein reines TCP-Content-Match erkennt nur sichtbare Klartextmarker. In einem ZIP kann der EICAR-String komprimiert sein. Deshalb braucht der ICAP-Layer für kleine Testarchive eine eigene lokale Sicherheitsprüfung oder Suricata File-/Archive-Erkennung mit korrekter Engine-Konfiguration.

## r6 Korrektur

r6 ergänzt einen deterministischen lokalen RESPMOD-Sicherheitsfilter vor der finalen FlowBus-Entscheidung.

Neue Konfiguration:

```bash
LOCAL_PREFILTER_ENABLED=1
LOCAL_BLOCK_MARKERS=EICAR-STANDARD-ANTIVIRUS-TEST-FILE,PROXYLAB-ICAP-RESPONSE-TRIGGER
LOCAL_ZIP_SCAN_ENABLED=1
LOCAL_ZIP_MAX_SCAN_BYTES=1048576
LOCAL_ZIP_MAX_DEPTH=2
LOCAL_ZIP_MAX_FILES=64
```

Der lokale Prefilter prüft:

- HTTP-Response-Header plus Body auf bekannte Blockmarker.
- HTTP-Body separat.
- Kleine ZIP-Dateien mit lokalen ZIP-Headern.
- ZIP-Methode 0, stored.
- ZIP-Methode 8, deflate.
- Verschachtelte ZIP-Dateien bis zur konfigurierten Tiefe.

Findet der lokale Sicherheitsfilter einen Marker, erzeugt er ein EVE-kompatibles internes Alert-Objekt und Path-B antwortet sofort mit ICAP 200 plus HTTP 403 Blockseite. Dadurch werden EICAR `.txt`, `.com`, kleine `.zip` und kleine doppelt gepackte `.zip` Testdownloads deterministisch blockiert, auch wenn Suricata-EVE später oder ohne eindeutige Korrelation eintrifft.

## Suricata-Pfad bleibt aktiv

Die Suricata-Regeln wurden zusätzlich erweitert:

- SID `9100600`: raw TCP payload EICAR response marker.
- SID `9100601`: normalisierte HTTP response body Prüfung über `file_data`.

Der lokale Prefilter ersetzt nicht den FlowBus. Er ist ein deterministischer Sicherheitsgurt für kleine hochkonfidente Marker und Labortests, während Suricata weiter alle FlowBus-Flows analysiert.

## Erwartete Metriken nach EICAR-Test

```text
icap_suricata_local_prefilter_scan_total > 0
icap_suricata_local_marker_block_total > 0
icap_suricata_requests_blocked_total steigt
```

Bei ZIP-EICAR zusätzlich:

```text
icap_suricata_local_zip_scan_total > 0
icap_suricata_local_zip_marker_block_total > 0
```

## Wichtige Logsuche

```bash
sudo journalctl -u icap-suricata-server --since "20 minutes ago" --no-pager | grep -E 'BLOCK|LOCAL_PREFILTER|EICAR|9100600|9100601'
sudo tail -n 300 /var/log/suricata-icap/eve.json | grep -E '9100600|9100601|EICAR'
```

## Bewertung

r6 ist für den nächsten Labortest empfohlen, weil der aktuelle r4/r5 Stand zwar funktionsfähig, aber für EICAR-RESPMOD nicht hart genug war. Besonders wichtig ist, dass dieser Fix auf der ICAP/Suricata-VM installiert wird; der Proxy muss nur neu gestartet werden, wenn sich die ICAP-Options oder Service-Erreichbarkeit geändert haben.
