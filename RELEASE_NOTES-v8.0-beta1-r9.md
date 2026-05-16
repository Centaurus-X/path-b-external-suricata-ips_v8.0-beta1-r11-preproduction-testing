# Release Notes — v8.0-beta1-r10

## Hauptänderung

v8.0-beta1-r10 entfernt lokale ICAP-EICAR-/Marker-Safety-Nets aus dem aktiven Enforcement-Pfad. Die Blockentscheidung ist wieder Suricata-authoritative.

## Neu

```text
- FlowBus-Live sendet synthetische Pakete aus den Endpoint-Namespaces.
- FLOWBUS_TX_MODE=netns-endpoint als Default.
- FLOWBUS_EGRESS_PROBE=1 als Default.
- FLOWBUS_NO_EGRESS_POLICY=block als Default.
- FLOWBUS_EGRESS_GRACE_MS=15 als kurze Nachlaufzeit für EVE-Drop-Events.
- Erweiterter SURICATA_ENGINE_POOL mit Namespace-/Endpoint-Feldern.
- Suricata-native EICAR-URL-Regel SID 9100602.
- Suricata-native EICAR-Response-Regeln SID 9100600/9100601.
- Neue Simulation tests/simulate-v8-suricata-native.py.
```

## Entfernt aus aktivem Pfad

```text
LOCAL_PREFILTER_ENABLED
LOCAL_BLOCK_MARKERS
LOCAL_ZIP_SCAN_ENABLED
LOCAL_BLOCK_URL_HOSTS
LOCAL_BLOCK_URL_BASENAMES
```

## Validierung

Siehe `VALIDATION-v8.0-beta1-r10-local-sim.txt`.
