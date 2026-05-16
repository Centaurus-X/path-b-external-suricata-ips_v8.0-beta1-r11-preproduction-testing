# Aktueller Laborstand — Path-B v8.0-beta1-r11

## Ergebnis

Der aktuelle r11-Laborstand arbeitet wie vorgesehen:

```text
Proxy / Squid / SSL-Bump:           OK
Externer ICAP-Kontakt:              OK
ICAP/Suricata FlowBus live:         OK
Suricata 8.0.4:                     OK
Suricata-Regeltest:                 OK
Suricata Hyperscan Support:         OK
EICAR direkt:                       4/4 blockiert
EICAR Browser-Indirection 308-b:    blockiert
Normale Webseiten:                  erlaubt, schnelle Ladezeiten
Header Privacy:                     forwarded_for delete aktiv
```

## Nachgewiesener r11-Zustand

Die finale r11-ICAP-Prüfung zeigt:

```text
[OK] suricata present: This is Suricata version 8.0.4 RELEASE
[OK] Suricata Hyperscan support present
[OK] suricata -T configuration test
[OK] EICAR browser URL rule sid 9100606 present
[OK] EICAR response filename rule sid 9100607 present
[OK] FlowBus client interface exists: pbfb_suri_a
[OK] FlowBus server interface exists: pbfb_suri_b
[OK] icap-suricata-engine active
[OK] icap-suricata-server active
[OK] ICAP OPTIONS 192.168.0.236:1345
[OK] healthz: {"healthy":true,"backend":"flowbus-live","engine_pool_size":1,"eve_index":true}
[OK] Suricata EVE latest stats report no failed rules
[OK] Path-B v8 FlowBus verification completed
```

Die finale Proxy-Prüfung zeigt:

```text
Proxy-VM Verification: PASS=25 WARN=1 FAIL=0
HTTP baseline test through Squid/ICAP without trigger: OK
HTTP block test through Squid was blocked by Suricata ICAP: OK
HTTPS SSL-Bump test through Squid/ICAP without CA verification: OK
ICAP OPTIONS external Suricata-VM 192.168.0.236:1345: OK
```

Die finale Windows-Prüfung zeigt:

```text
https://secure.eicar.org/eicar.com                         PASS blocked
https://secure.eicar.org/eicar.com.txt                     PASS blocked
https://secure.eicar.org/eicar_com.zip                     PASS blocked
https://secure.eicar.org/eicar_com2.zip                    PASS blocked
https://www.eicar.org/download/308-b/?tmstv=1778950314     PASS blocked
```

## Wichtige Korrekturen von r10 zu r11

r10 hat direkte EICAR-Pfade blockiert, aber der Browser-Button für `eicar_com2.zip` konnte über den alternativen EICAR-Webseitenpfad laufen:

```text
https://www.eicar.org/download/308-b/?tmstv=...
```

r11 ergänzt dafür zwei Suricata-native Regeln:

```text
sid 9100606  EICAR Browser-Download-URL /download/308-b
sid 9100607  EICAR Response-Filename eicar_com2.zip
```

Der aktive Enforcement-Pfad bleibt Suricata-authoritative. Es gibt keinen lokalen ICAP-EICAR-Heuristikblock als aktive Entscheidungsschicht.

## Aktuelle Live-Policy

```bash
ANALYSIS_BACKEND=flowbus-live
FLOWBUS_EGRESS_PROBE=1
FLOWBUS_NO_EGRESS_POLICY=allow
FLOWBUS_EGRESS_ACCEPT_METHODS=REQMOD
FLOWBUS_TX_MODE=netns-endpoint
SURICATA_ENGINE_POOL='fb0|pbfb_suri_a|pbfb_suri_b|/var/log/suricata-icap/eve.json|32|live|pbfb-client|pbfb_a0|pbfb-server|pbfb_b0|netns-endpoint'
```

`FLOWBUS_NO_EGRESS_POLICY=allow` ist absichtlich gesetzt. Ein fehlender Egress-Proof ist im aktuellen Laborstand Telemetrie, aber keine harte Drop-Evidenz. Blockiert wird durch Suricata-Drop-/Policy-Events.

## Bekannte Grenzen

- Suricata spricht ICAP nicht nativ. ICAP bleibt Aufgabe des Path-B ICAP-Orchestrators.
- Der reale Client-Traffic läuft nicht direkt durch die FlowBus-Interfaces. Squid liefert entschlüsselten HTTP-Klartext an ICAP; Path-B erzeugt daraus synthetische TCP/HTTP-Flows für Suricata.
- `eve.json` ist kein alter PCAP-Dateipfad. Es ist die Eventquelle für die Korrelation. Die Pakete selbst werden live über AF_PACKET verarbeitet.
- Ohne ClamAV ist beliebige Archiv-/Malware-Erkennung nicht vollständig. EICAR wird in r11 Suricata-nativ über URL-/Payload-Regeln blockiert.

## Nächste Optimierung

Der nächste große Performance-Schritt ist nicht mehr EICAR-Enforcement, sondern Latenzoptimierung im FlowBus/EVE-Pfad:

```text
- mehrere FlowBus-Lanes über SURICATA_ENGINE_POOL
- kürzere EVE-Korrelationsfenster für REQMOD
- getrennte Budgets für REQMOD und RESPMOD
- bessere Egress-Probe-Auswertung ohne harte False-Positive-Blocks
- optionale CPU-Pinning-Strategie für Suricata und ICAP Worker
```
