# Path-B v8.0-beta1-r8 — tiefe Log-/Code-Diagnose

## Zusammenfassung

Der aktuelle Laborstand ist funktional: Proxy, SSL-Bump, ICAP OPTIONS, REQMOD/RESPMOD, FlowBus-live und Windows-Curl-EICAR-Tests laufen. Der verbleibende Befund war kein kompletter Architekturfehler, sondern eine Kombination aus Suricata-Regelvalidierung, Browser-Proxy-Zustand und noch zu hoher EVE-Wartezeit im sauberen FlowBus-Pfad.

## Befund 1 — Proxy/ICAP Grundsystem

Proxy r7:

```text
Proxy-VM Verification: PASS=25 WARN=1 FAIL=0
ICAP OPTIONS external Suricata-VM 192.168.0.236:1345 OK
HTTP baseline OK
HTTP block test OK
HTTPS SSL-Bump OK
```

ICAP/Suricata:

```text
Suricata 8.0.4 RELEASE
pbfb_suri_a vorhanden
pbfb_suri_b vorhanden
icap-suricata-engine active
icap-suricata-server active
```

Bewertung: Der Grundbetrieb ist korrekt.

## Befund 2 — `suricata -T failed` und `rules_failed=1`

Im r7-Installationslog tauchte auf:

```text
[pathb-icap] Step 5/11 — validate Suricata configuration
[fail] suricata -T failed
```

Später zeigen Suricata-EVE-Stats:

```json
"detect": {
  "engines": [
    {"rules_loaded": 10, "rules_failed": 1}
  ]
}
```

Interpretation: Mindestens eine Suricata-Regel wurde nicht geladen. Der wahrscheinlichste Kandidat war die r7-EICAR-URL-Evidenzregel mit `pcre` und mehreren sticky buffers. Die synchrone ICAP-Blockentscheidung wurde zwar lokal korrekt getroffen, aber der Suricata-Evidenzpfad war nicht sauber.

r8-Fix:

- r7-EICAR-URL-Regel vereinfacht.
- Installer validiert `suricata -T` ohne zusätzliche Live-Capture-Runmode-Argumente.
- Verify bricht jetzt ab, wenn die neuesten EVE-Stats `rules_failed > 0` melden.

## Befund 3 — EICAR im Browser vs. Testskript

`Test-PathB-EICAR.ps1` nutzt explizit:

```text
curl.exe -x http://192.168.0.232:3128
```

Der Browser nutzt dagegen WinINET beziehungsweise seine eigene Proxy-Konfiguration. In deinem Ablauf wurde am Ende ausgeführt:

```powershell
.\Set-PathB-SystemProxy.ps1 -Disable
```

Danach kann der Browser wieder direkt ins Internet gehen. Dann können Browser-Ergebnisse anders aussehen als das Testskript.

r8-Fix:

- `Test-PathB-EICAR.ps1` warnt, wenn WinINET nicht auf den Path-B-Proxy zeigt.
- Der lokale EICAR-URL-Prefilter akzeptiert mehr Browser-Varianten wie `eicar_com2.zip/` und Query-URLs.

## Befund 4 — FlowBus/EVE-Latenz

Die Metriken und Logs zeigen viele Requests bei rund 450 ms:

```text
avg_flowbus_eve_wait_ms ≈ 448 ms
avg_flowbus_total_ms    ≈ 449 ms
flowbus_engine_eve_timeout_total sehr hoch
```

Interpretation: Viele normale, nicht bösartige Requests warten bis zur EVE-Deadline. Das ist funktional, aber noch nicht optimal für v8-final.

Nächste Optimierung:

```text
lokale schnelle Entscheidung
  -> EVE nur bei riskanten Requests hart abwarten
  -> saubere Requests optional async-monitoren
  -> FlowBus-Lane-Pool/CPU-Pinning/Rule-Profiling optimieren
```

## Befund 5 — Heise-Konsole

Die Browser-Konsole zeigt viele 400/404/451/503 bei Werbe-/Consent-/Adtech-Endpunkten. Das ist kein klarer Path-B-Blockbefund. Solche Seiten laden viele Drittanbieterressourcen und sind als Latenz-/Kompatibilitätstest nützlich, aber nicht als Malware-Blocktest.

## r8 Codeänderungen

- `icap_suricata_server.py`
  - robuster URL-Host-Matcher
  - mehrfaches URL-Decoding
  - Trailing-Slash-/Query-/Fragment-Normalisierung
  - robustere EICAR-Basename-Erkennung
  - doppelten terminalen Chunk im ICAP-Blockbody entfernt

- `icap-cleartext.rules`
  - komplexe r7-PCRE-Regel ersetzt durch einfache HTTP-Regel mit `http.host` und `http.uri` content-Matches

- `install-icap-suricata.sh`
  - `suricata -T` nicht mehr mit `--af-packet` kombiniert

- `verify-icap-suricata.sh`
  - prüft `rules_failed` in den neuesten EVE-Stats

- `Test-PathB-EICAR.ps1`
  - warnt bei deaktiviertem/falschem WinINET-Proxy

## Erwartetes Ergebnis nach r8

```text
Suricata rules_failed = 0
ICAP OPTIONS OK
healthz OK
metrics OK
Test-PathB-EICAR.ps1: 4/4 PASS blocked
Browser-EICAR: blockiert, solange Browser wirklich über Path-B läuft
```
