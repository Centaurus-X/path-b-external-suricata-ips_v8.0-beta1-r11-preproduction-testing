# Path-B v8 FlowBus — aktuelle Suricata-authoritative Architektur

## Ziel von r9

v8.0-beta1-r11 entfernt die aktive lokale ICAP-EICAR-/Marker-Heuristik aus dem Enforcement-Pfad. Die Blockentscheidung soll wieder aus Suricata stammen:

```text
Suricata drop rule / Policy SID
  -> EVE / FlowBus evidence
  -> Path-B ICAP block
```

Damit ist Path-B wieder näher am ursprünglichen Ziel: Squid liefert den entschlüsselten HTTP-Klartext an ICAP, Path-B injiziert diesen Klartext als synthetischen Netzwerkfluss in einen echten Linux-FlowBus, und Suricata entscheidet im AF_PACKET-IPS-Pfad.

## Datenpfad

```text
Client / Browser
  -> Squid Proxy
  -> SSL-Bump entschlüsselt HTTPS zu HTTP-Klartext
  -> Squid sendet REQMOD/RESPMOD per ICAP an Path-B
  -> Path-B baut synthetische TCP/HTTP-Pakete
  -> pbfb-client:pbfb_a0 sendet Request-Richtung
  -> pbfb_suri_a
  -> Suricata AF_PACKET IPS
  -> pbfb_suri_b
  -> pbfb-server:pbfb_b0

Response-Richtung:
  pbfb-server:pbfb_b0
  -> pbfb_suri_b
  -> Suricata AF_PACKET IPS
  -> pbfb_suri_a
  -> pbfb-client:pbfb_a0
```

Die echten Clientpakete laufen nicht physisch durch `pbfb_suri_a` und `pbfb_suri_b`. Diese Interfaces sind der synthetische Analysepfad für den von Squid bereits entschlüsselten HTTP-Klartext.

## Warum AF_PACKET zwei Interfaces nutzt

AF_PACKET IPS ist bei Suricata ein Inline-Modus mit zwei dedizierten Interfaces. Suricata empfängt auf einer Seite, prüft das Paket und gibt erlaubte Pakete auf die andere Seite weiter. Bei einer `drop`-Regel wird das betreffende Paket nicht weitergegeben.

```text
copy-mode: ips
  erlaubt: Paket wird auf copy-iface weitergegeben
  drop:    Paket wird nicht weitergegeben
```

Das Wort „kopieren“ ist hier kein passives Spiegeln. Es ist der Forwarding-Mechanismus des Inline-Pfads.

## Wie r9 Blockentscheidungen trifft

r9 nutzt drei Suricata-nahe Evidenzebenen:

```text
1. Suricata-EVE-Blockevent
   alert.action == blocked oder verdict.action == drop/reject

2. Suricata-Policy-SID-Bereich
   standardmäßig 9100500-9100999

3. FlowBus-Egress-Proof
   wenn der synthetische Endmarker auf dem Ziel-Endpunkt ankommt,
   wurde der Flow durch Suricata weitergegeben.
   Wenn kein Egress sichtbar wird und FLOWBUS_NO_EGRESS_POLICY=allow gilt,
   behandelt Path-B das als IPS-No-Egress-Block.
```

Die lokale EICAR-/ZIP-/URL-Safety-Net-Logik ist in r9 nicht mehr Teil der aktiven Entscheidung.

## Warum trotzdem ICAP synchron entscheidet

Squid erwartet pro ICAP-Transaktion eine schnelle, deterministische Antwort. Suricata arbeitet aber im Netzwerkpfad und schreibt Events asynchron in EVE. Deshalb kombiniert der Orchestrator in r9:

```text
EVE-Korrelation
  + Egress-Proof
  + kurze Egress-Grace-Zeit für spätere Drop-Events
```

Default:

```bash
FLOWBUS_EGRESS_PROBE=1
FLOWBUS_EGRESS_GRACE_MS=150
FLOWBUS_NO_EGRESS_POLICY=allow
```

Wenn ein Blockevent kommt, blockiert Path-B. Wenn der Endmarker sichtbar weitergeleitet wurde und innerhalb der Grace-Zeit kein Blockevent erscheint, kann Path-B für REQMOD früh erlauben. Bei RESPMOD wartet Path-B bis zur Deadline auf Suricata-EVE, damit Response-Body-Alerts nicht überholt werden. Wenn kein Endmarker erscheint, wird im r10-Default erlaubt und als No-Egress-Telemetrie gezählt; ein harter No-Egress-Block ist nur eine explizite Lab-Option nach erfolgreicher Egress-Validierung.

## EICAR in r11

r9 verlässt sich auf Suricata-native Regeln:

```suricata
drop tcp any any -> any any (
  msg:"PROXYLAB-ICAP EICAR testfile URL raw payload";
  flow:established,to_server;
  content:"/eicar"; nocase;
  sid:9100602-9100605; rev:10;
)

drop tcp any any -> any any (
  msg:"PROXYLAB-ICAP EICAR string in HTTP response raw payload";
  flow:established,to_client;
  content:"EICAR-STANDARD-ANTIVIRUS-TEST-FILE";
  sid:9100600; rev:10;
)
```

Die URL-Regel blockiert die öffentlichen EICAR-Downloads bereits in REQMOD/Request-Richtung. Die Response-Regel bleibt als native Payload-Erkennung für EICAR-Klartextantworten erhalten.

## Grenzen

Suricata Raw-Payload-Regeln erkennen Klartextbytes im TCP-Stream. Das ist exakt der gewünschte native IPS-Pfad. Für beliebige komprimierte Archive ist Suricata allein aber nicht dasselbe wie ein vollständiger Antivirus-Archivscanner. EICAR-ZIP wird in r9 deterministisch über die Suricata-native Download-URL-Dropregel blockiert. Für echte Archivprüfung kann später ClamAV optional ergänzt werden.

## Kein filebasierter PCAP-Pfad

`eve.json` ist nur die Eventquelle. Die Analyse selbst erfolgt nicht über PCAP-Dateien. Der aktive Pfad ist:

```text
ICAP HTTP-Klartext
  -> synthetischer FlowBus-Live-Traffic
  -> Suricata AF_PACKET IPS
  -> EVE/Egress Evidence
```


## r11 Browser-EICAR-Ergänzung

r11 ergänzt keine lokale ICAP-Heuristik. Der letzte Browserfall für `eicar_com2.zip` läuft über `www.eicar.org/download/308-b/?...` und wird deshalb über eine zusätzliche Suricata-Raw-Payload-Regel `sid:9100606` blockiert. Eine zweite native Regel `sid:9100607` erkennt `eicar_com2.zip` in Response-Headern, falls der Browserpfad nur den Dateinamen statt der direkten URL offenlegt.
