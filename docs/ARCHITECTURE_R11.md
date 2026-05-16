# Path-B v8.0-beta1-r11 — Architektur

## Kernidee

Path-B v8.0-beta1-r11 verbindet Squid SSL-Bump, ICAP und Suricata AF_PACKET IPS über einen synthetischen FlowBus. Der reale Client-Traffic läuft durch Squid. Suricata analysiert nicht den verschlüsselten Außenverkehr direkt, sondern den von Squid/ICAP gelieferten HTTP-Klartext als synthetischen TCP/HTTP-Flow.

## Datenpfad

```text
Windows Client 192.168.0.233
  -> Squid Proxy 192.168.0.232:3128
  -> SSL-Bump / HTTP-Klartext
  -> ICAP REQMOD/RESPMOD
  -> ICAP/Suricata VM 192.168.0.236:1345
  -> FlowBus netns-endpoint
  -> Suricata AF_PACKET IPS
  -> EVE/fast.log
  -> ICAP allow/block
```

## FlowBus-Labtopologie

```text
pbfb-client namespace:pbfb_a0
  -> host:pbfb_suri_a
      Suricata AF_PACKET IPS
  -> host:pbfb_suri_b
  -> pbfb-server namespace:pbfb_b0
```

Suricata arbeitet in `copy-mode: ips`. Erlaubte Pakete werden auf das Gegeninterface weitergegeben. Bei `drop` wird das Paket nicht weitergegeben. Path-B korreliert diese Entscheidung über EVE/fast.log und erzeugt daraus die synchrone ICAP-Entscheidung für Squid.

## Aktive FlowBus-Konfiguration

```bash
ANALYSIS_BACKEND=flowbus-live
FLOWBUS_CLIENT_IFACE=pbfb_suri_a
FLOWBUS_SERVER_IFACE=pbfb_suri_b
FLOWBUS_EGRESS_PROBE=1
FLOWBUS_NO_EGRESS_POLICY=allow
FLOWBUS_EGRESS_ACCEPT_METHODS=REQMOD
FLOWBUS_TX_MODE=netns-endpoint
SURICATA_ENGINE_POOL='fb0|pbfb_suri_a|pbfb_suri_b|/var/log/suricata-icap/eve.json|8|live|pbfb-client|pbfb_a0|pbfb-server|pbfb_b0|netns-endpoint'
```

## Aktive EICAR-Regeln

```text
9100600  EICAR string in HTTP response raw payload
9100602  EICAR download URL eicar.com raw payload
9100603  EICAR download URL eicar.com.txt raw payload
9100604  EICAR download URL eicar_com.zip raw payload
9100605  EICAR download URL eicar_com2.zip raw payload
9100606  EICAR browser download URL /download/308-b raw payload
9100607  EICAR response filename eicar_com2.zip raw payload
```

## Wichtigste Grenze

Suricata unterstützt in diesem Setup kein natives ICAP und sendet keinen direkten Funktionsrückgabewert an den ICAP-Prozess. Die Synchronisierung erfolgt über EVE/fast.log und FlowBus-Evidenz. Genau deshalb ist Path-B der Orchestrator zwischen Squid-ICAP und Suricata-AF_PACKET.

## Visualisierungen

- `docs/assets/system-architecture-pathb-v8-r11.svg`
- `docs/assets/workflow-pathb-v8-r11.svg`
