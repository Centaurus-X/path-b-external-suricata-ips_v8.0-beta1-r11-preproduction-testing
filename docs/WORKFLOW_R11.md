# Path-B v8.0-beta1-r11 — Workflow

## Installationsworkflow

```text
1. ZIP auf ICAP/Suricata-VM und Proxy-VM kopieren
2. init-config.sh mit echten LAN-IP-Adressen ausführen
3. ICAP/Suricata installieren
4. ICAP/Suricata verifizieren
5. Proxy installieren
6. Proxy verifizieren
7. Windows-Client-Kit importieren
8. Windows-Proxy aktivieren
9. HTTP/HTTPS/EICAR testen
10. Logs und Metriken prüfen
```

## Laufzeitworkflow

```text
Client request
  -> Squid explicit proxy 192.168.0.232:3128
  -> SSL-Bump erzeugt HTTP-Klartext für ICAP
  -> Squid sendet REQMOD und RESPMOD an 192.168.0.236:1345
  -> Path-B ICAP-Orchestrator baut synthetischen FlowBus-Klartextflow
  -> Suricata AF_PACKET IPS prüft Raw Payload und HTTP-nahen Klartext
  -> Suricata schreibt EVE/fast.log
  -> Path-B korreliert Suricata-Drop/Policy-Event
  -> Squid erhält ICAP allow oder block
  -> Client sieht normale Seite oder Path-B-Blockseite
```

## Entscheidungsworkflow

```text
Suricata Drop-/Policy-Event innerhalb Deadline
  -> ICAP block
  -> HTTP 403 mit X-Blocked-By

Kein Drop-/Policy-Event
  -> ICAP allow nach Policy

Kein Egress im FlowBus
  -> aktuell nicht automatisch blockieren
  -> Telemetrie, da No-Egress allein im Labor nicht beweissicher genug ist
```

## Sicherheitsprinzip

Der aktive r11-Pfad ist Suricata-authoritative. Lokale ICAP-EICAR-Heuristiken sind nicht aktiv. EICAR wird über native Suricata-Regeln erkannt.
