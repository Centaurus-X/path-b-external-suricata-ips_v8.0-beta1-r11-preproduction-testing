# v8.0-beta1-r10 — Suricata-authoritative FlowBus IPS

## Änderung gegenüber r8

r8 enthielt lokale ICAP-Safety-Nets für EICAR/Marker. Diese waren hilfreich zum Debuggen, widersprechen aber dem Ziel, dass Suricata selbst die IPS-Erkennung und den Drop liefert.

r9 entfernt diese Safety-Nets aus dem aktiven Enforcement-Pfad.

## Neue Architekturentscheidung

```text
Suricata ist die primäre Detektions- und Drop-Instanz.
Path-B entscheidet ICAP synchron auf Basis von:
  - Suricata EVE-Drop-/Blockevents,
  - Suricata Policy-SID-Bereich,
  - FlowBus-Egress-Proof bzw. No-Egress-Fail-Closed.
```

## Neue Live-Topologie

r9 injiziert Pakete nicht mehr primär auf den hostseitigen Suricata-Interfaces, sondern aus den virtuellen Endpunkten:

```text
REQMOD:
  pbfb-client:pbfb_a0
    -> pbfb_suri_a
    -> Suricata AF_PACKET IPS
    -> pbfb_suri_b
    -> pbfb-server:pbfb_b0

RESPMOD:
  pbfb-server:pbfb_b0
    -> pbfb_suri_b
    -> Suricata AF_PACKET IPS
    -> pbfb_suri_a
    -> pbfb-client:pbfb_a0
```

Dadurch ist `pbfb_suri_a <-> pbfb_suri_b` wirklich der Wächterpfad und nicht nur eine passive Injektionsfläche.

## Neue Konfiguration

```bash
ANALYSIS_BACKEND=flowbus-live
FLOWBUS_EGRESS_PROBE=1
FLOWBUS_EGRESS_GRACE_MS=150
FLOWBUS_NO_EGRESS_POLICY=allow
FLOWBUS_TX_MODE=netns-endpoint
FLOWBUS_CLIENT_NS=pbfb-client
FLOWBUS_SERVER_NS=pbfb-server
FLOWBUS_CLIENT_NS_IFACE=pbfb_a0
FLOWBUS_SERVER_NS_IFACE=pbfb_b0
SURICATA_ENGINE_POOL='fb0|pbfb_suri_a|pbfb_suri_b|/var/log/suricata-icap/eve.json|32|live|pbfb-client|pbfb_a0|pbfb-server|pbfb_b0|netns-endpoint'
```

## Neue Suricata-Regeln

Die EICAR-Erkennung ist Suricata-nativ:

```suricata
drop tcp any any -> any any (msg:"PROXYLAB-ICAP EICAR testfile URL raw payload"; flow:established,to_server; content:"/eicar"; nocase; classtype:trojan-activity; metadata:proxylab_policy block, direction request; sid:9100602; rev:3;)

drop tcp any any -> any any (msg:"PROXYLAB-ICAP EICAR string in HTTP response raw payload"; flow:established,to_client; content:"EICAR-STANDARD-ANTIVIRUS-TEST-FILE"; classtype:trojan-activity; metadata:proxylab_policy block, direction response; sid:9100600; rev:10;)
```

## Entfernt aus aktivem Pfad

```text
LOCAL_PREFILTER_ENABLED
LOCAL_BLOCK_MARKERS
LOCAL_ZIP_SCAN_ENABLED
LOCAL_BLOCK_URL_HOSTS
LOCAL_BLOCK_URL_BASENAMES
```

Historische r6/r7-Dokumente bleiben im Archiv, beschreiben aber nicht mehr den aktiven r9-Pfad.

## Erwarteter EICAR-Test

Diese Tests müssen über den Proxy blockieren:

```text
https://secure.eicar.org/eicar.com
https://secure.eicar.org/eicar.com.txt
https://secure.eicar.org/eicar_com.zip
https://secure.eicar.org/eicar_com2.zip
```

Die erwartete Antwort ist:

```text
HTTP/1.1 403 Forbidden
X-Blocked-By: Proxylab-PathB-ICAP-Suricata-FlowBus
```

## Wichtige Diagnosekommandos

```bash
sudo suricata -T -c /etc/suricata-icap/suricata-icap.yaml
sudo grep -nE '9100600|9100601|9100602|EICAR' /etc/suricata-icap/rules/icap-cleartext.rules
sudo tail -n 200 /var/log/suricata-icap/eve.json | jq 'select(.event_type=="alert")'
curl -s http://192.168.0.236:2345/metrics | grep -E 'egress|flowbus|blocked|alerts'
```

## Performance-Richtung

r9 entfernt das vorgeschlagene Risk-Scoring aus der Zielarchitektur. Der Performance-Fokus liegt stattdessen auf:

```text
1. endpoint-basierter FlowBus statt hostseitiger Injektion,
2. Egress-Proof statt Warten bis zur vollen EVE-Deadline,
3. kurze Egress-Grace-Zeit für nachlaufende Suricata-Drop-Events,
4. später mehrere FlowBus-Lanes über SURICATA_ENGINE_POOL.
```
