# Path-B v8.0 Alpha/Beta Entwicklungsbericht

Stand: 2026-05-16

## Ergebnis

Die v8-Linie wurde auf FlowBus umgestellt. Der aktive filebasierte Analysepfad aus v5/v6/v7 ist aus der Runtime entfernt. Die neue Linie enthält:

- `v8.0-alpha1`: Analysis-Orchestrator, Deadline-Budget, einheitlicher Verdict-Contract, Event-getriebener EVE-Index, FlowBus-Simulation.
- `v8.0-alpha2`: Alpha1 plus Linux-FlowBus-Live-Scaffolding, AF_PACKET-Emit, veth-Lab-Topologie, Suricata-8-IPS-Konfiguration.
- `v8.0-beta1-r3`: Alpha2-basierter Messkandidat für das reale Labor.

## Entfernte alte Runtime-Bausteine

Nicht mehr vorhanden:

```text
icap-vm/src/pcap_builder.py
icap-vm/src/suricata_client.py
icap-vm/src/suricata_engine_pool.py
scripts/hotfix-latest-icap-runtime.sh
scripts/hotfix-v5.12-icap-runtime.sh
```

Eine Paketprüfung auf alte Runtime-Begriffe ergab keine Treffer für alte v5/v6/v7-Dateipfade, alte Quickstarts oder alte Socket-/Pipeline-Variablen.

## Neue Runtime-Bausteine

```text
icap-vm/src/packet_builder.py
icap-vm/src/virtual_flowbus.py
icap-vm/src/flowbus_engine_pool.py
icap-vm/src/flowbus_orchestrator.py
icap-vm/src/eve_event_index.py
icap-vm/src/flowbus_live.py
```

Der ICAP-Server verwendet jetzt ausschließlich den FlowBus-Orchestrator:

```text
ICAP REQMOD/RESPMOD
  -> Analysis-Orchestrator
  -> FlowBus engine/lane pool
  -> flowbus-sim oder flowbus-live
  -> EVE Event-Index
  -> allow/block/fail-open/fail-closed
```

## FlowBus Engine Pool

`SURICATA_ENGINE_POOL` bleibt erhalten, wurde aber inhaltlich geändert:

```bash
SURICATA_ENGINE_POOL='fb0|pbfb_suri_a|pbfb_suri_b|/var/log/suricata-icap/eve.json|32|live'
```

Format:

```text
name|client_side_interface|server_side_interface|eve_path|concurrency|mode
```

`mode` ist `sim` oder `live`.

## Live-Topologie

Alpha2/Beta enthalten:

```text
icap-vm/scripts/setup-flowbus-lab.sh
icap-vm/configs/suricata-icap.yaml
icap-vm/configs/icap-suricata-engine.service
icap-vm/configs/icap-suricata-server.service
```

Default-Lab:

```text
pbfb-client:pbfb_a0 <-> host:pbfb_suri_a -- Suricata AF_PACKET IPS -- host:pbfb_suri_b <-> pbfb-server:pbfb_b0
```

## Dokumentation aktualisiert

Aktualisierte Hauptdokumente:

```text
README.md
QUICKSTART-v8.0-alpha2.md
RELEASE_NOTES-v8.0-alpha1.md
RELEASE_NOTES-v8.0-alpha2.md
RELEASE_NOTES-v8.0-beta1-r3.md
VALIDATION-v8.0-alpha2.txt
docs/ARCHITECTURE.md
docs/FLOWBUS.md
docs/FLOWBUS_LIVE_LAB.md
docs/SURICATA8_NOTES.md
docs/PERFORMANCE.md
docs/OPERATIONS.md
docs/TROUBLESHOOTING.md
docs/V8_ALPHA1_ALPHA2_PROGRESS.md
docs/V8_BETA1_TEST_PLAN.md
wiki/*
```

## Lokale Tests

Die Tests wurden lokal ohne echte Suricata-Live-Engine ausgeführt. Validiert wurden Syntax, Simulation, Policy-Logik, EVE-Index und FlowBus-Paketmodell.

| Paket | Compile | Bash Syntax | Clean Requests | Clean Durchsatz | Clean p50 | Clean p95 | EICAR Requests | EICAR Blocked | EICAR p95 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| v8.0-alpha1 | PASS | PASS | 320 | 3944.1 rps | 0.148 ms | 0.250 ms | 64 | 64 | 0.240 ms |
| v8.0-alpha2 | PASS | PASS | 320 | 3861.5 rps | 0.149 ms | 0.263 ms | 64 | 64 | 0.260 ms |
| v8.0-beta1-r3 | PASS | PASS | 320 | 3999.2 rps | 0.149 ms | 0.259 ms | 64 | 64 | 0.275 ms |

## Einschränkungen

Diese lokalen Werte sind Simulationen. Sie ersetzen keine reale Prüfung von:

- Suricata 8 AF_PACKET Copy/Drop-Verhalten,
- realen EVE-Events,
- egress proof über `FLOWBUS_EGRESS_PROBE=1`,
- Squid SSL-Bump unter Browserlast,
- Multi-Lane-Pool mit mehreren Suricata-Instanzen.

## Nächster Schritt

Empfohlen für deinen Test:

1. `v8.0-beta1-r3` entpacken.
2. `deployment.env` aus dem Template erzeugen.
3. Erst mit `FLOWBUS_EGRESS_PROBE=0` live testen.
4. EVE Blockevents für EICAR/Marker prüfen.
5. Danach `FLOWBUS_EGRESS_PROBE=1` aktivieren und Allow-Latenz messen.
6. Metriken, EVE-Auszug und Journal-Auszug zurückgeben.
