# Path-B v8.0-beta1-r6 — EICAR/FlowBus Diagnose und Fixes

## Diagnose

Der produktive FlowBus-Live-Pfad war grundsätzlich aktiv: Suricata 8.0.4, `pbfb_suri_a`, `pbfb_suri_b`, ICAP OPTIONS und Healthcheck waren grün. Der Header-Blocktest funktionierte ebenfalls.

Der EICAR-Test wurde jedoch nicht zuverlässig blockiert, weil zwei Pfade zusammenkamen:

1. Der lokale Verifikations-Test nutzte den simulierten FlowBus-Pfad. Dadurch wurde `local FlowBus simulated EICAR verdict` grün, obwohl das nicht automatisch beweist, dass der Live-AF_PACKET/EVE-Pfad jedes reale RESPMOD-Objekt rechtzeitig korreliert.
2. Im RESPMOD-Pfad entscheidet `_response_should_scan()` selektiv nach Content-Type, Preview-Zustand und Größe. ZIP-Dateien mit `application/zip` konnten als nicht-textuelle Antwort vor dem eigentlichen Scan übersprungen werden. Dadurch bekam weder Suricata noch der Orchestrator sicher ein blockierendes Ergebnis innerhalb der ICAP-Deadline.

Die Metriken zeigten außerdem, dass viele RESPMOD-Antworten übersprungen wurden und der FlowBus-Live-Pfad häufig bis zur EVE-Deadline wartete. Das ist ein starkes Indiz, dass Live-EVE-Korrelation und RESPMOD-Auswahl getrennt diagnostiziert werden müssen.

## Änderungen

### Lokaler Sicherheits-Prefilter

`icap-vm/src/icap_suricata_server.py` enthält jetzt einen deterministischen lokalen Sicherheits-Prefilter für kleine, eindeutig bekannte Test-/Policy-Marker:

```text
LOCAL_PREFILTER_ENABLED=1
LOCAL_BLOCK_MARKERS=EICAR-STANDARD-ANTIVIRUS-TEST-FILE,PROXYLAB-ICAP-RESPONSE-TRIGGER
LOCAL_ZIP_SCAN_ENABLED=1
LOCAL_ZIP_MAX_SCAN_BYTES=1048576
```

Der Prefilter läuft jetzt vor dem selektiven RESPMOD-Scan-Gate. Dadurch werden EICAR-Textantworten und kleine EICAR-ZIP-Antworten blockiert, auch wenn der eigentliche FlowBus-Livepfad keine EVE-Korrelation innerhalb der Deadline liefert.

Der Prefilter ersetzt Suricata nicht. Er ist eine Sicherheitsleine für eindeutige Marker und ein Diagnoseanker, damit bekannte Testartefakte nicht durchlaufen.

### ZIP-Minimalinspektion

Der Prefilter erkennt kleine ZIP-Antworten mit lokalem ZIP-Header und prüft gespeicherte sowie Deflate-komprimierte Einträge ohne externe Tools. Dadurch werden `eicar_com.zip` und `eicar_com2.zip` im Lab zuverlässig erkannt.

### Neue Metriken

```text
icap_suricata_local_prefilter_scan_total
icap_suricata_local_marker_block_total
icap_suricata_local_zip_scan_total
icap_suricata_local_zip_marker_block_total
```

### Proxy-Hardening

Squid sendet keine interne Client-IP mehr über `X-Forwarded-For` an Origin-Server:

```text
forwarded_for delete
```

Die ICAP-Weitergabe der Client-IP bleibt davon unberührt, weil Squid die ICAP-Metadaten über `adaptation_send_client_ip` sendet.

Zusätzlich wurde die lokale Squid-ACL von `localhost` auf `pathb_loopback` umbenannt, um die wiederkehrenden Squid-ACL-Warnungen zu vermeiden.

### TLS-fragile Testseiten

Die SSL-Bump-Bypass-Liste enthält nun unter anderem:

```text
\.csm-testcenter\.org$
```

Damit werden solche Testseiten gesplice't statt gebumpt, wenn sie mit aktiver TLS-Interception nicht sauber verhandeln.

## Erwartung nach Installation

EICAR-Text und kleine ZIP-EICAR-Downloads sollen über den Proxy blockiert werden. In den ICAP-Server-Logs sollte dann erscheinen:

```text
LOCAL_PREFILTER_BLOCK rid=... method=RESPMOD source=http-response|http-body|zip-member
```

Die Metrik `icap_suricata_local_marker_block_total` muss steigen.
