# Path-B v8.0-beta1-r10 Fixes

## Ziel

r10 korrigiert den r9-Zwischenstand, in dem normale Webseiten durch den neuen
FlowBus-No-Egress-Pfad geblockt werden konnten.

## Diagnose

r9 setzte im Live-Lab standardmäßig:

```bash
FLOWBUS_EGRESS_PROBE=1
FLOWBUS_NO_EGRESS_POLICY=block
FLOWBUS_TX_MODE=netns-endpoint
```

Damit wurde aus einem fehlenden Egress-Marker direkt ein synchroner ICAP-Block:

```text
PROXYLAB-ICAP Suricata IPS no egress after FlowBus injection
```

Das war zu aggressiv. Ein fehlender Egress-Marker ist in diesem Lab-Aufbau noch
keine ausreichend belastbare Suricata-Drop-Evidenz. Ursachen können Timing,
AF_PACKET/veth-Namespace-Eigenheiten, Marker-Platzierung, Probe-Race oder ein
unvollständiger Testfluss sein. Suricata-native Drop-/Alert-Events bleiben die
autoritative Blockquelle.

## Änderung

Neue Defaults:

```bash
FLOWBUS_EGRESS_PROBE=1
FLOWBUS_EGRESS_GRACE_MS=150
FLOWBUS_NO_EGRESS_POLICY=allow
FLOWBUS_EGRESS_ACCEPT_METHODS=REQMOD
```

Konsequenz:

- Suricata-Drop-/Policy-Events blockieren weiterhin synchron.
- No-Egress blockiert nicht mehr standardmäßig.
- Egress-Proof dient primär als Allow-/Telemetry-Signal.
- Frühes Egress-Allow wird standardmäßig nur für REQMOD verwendet.
- RESPMOD wartet weiter auf Suricata-EVE bis zur Deadline, damit Response-Body-Alerts nicht durch ein frühes Header-Egress überholt werden.

## Suricata-Regeln

r10 ersetzt die problematischen HTTP-Sticky-Buffer-Testregeln im lokalen
FlowBus-Regelsatz durch robuste Raw-Payload-Regeln. Damit passt der Regelsatz
besser zur aktuellen FlowBus-Zielarchitektur: unverschlüsselter synthetischer
TCP/HTTP-Klartext wird Suricata-native über `drop tcp ... content:...` geprüft.

Die EICAR-URL-Erkennung wurde in vier explizite Raw-Payload-Regeln aufgeteilt:

```text
/eicar.com
/eicar.com.txt
/eicar_com.zip
/eicar_com2.zip
```

## Erwarteter Zustand

Normale Webseiten dürfen nicht mehr durch `no egress after FlowBus injection`
geblockt werden. EICAR soll weiterhin durch Suricata-SID `9100600` bis
`9100605` blockiert werden.
