# Path-B v8 — Architekturantworten Suricata/FlowBus

## Kann `SURICATA_ENGINE_POOL` im FlowBus-System weiter verwendet werden?

Ja. In v8 steht ein Pool-Eintrag nicht mehr für eine Datei-Queue-Engine, sondern für eine FlowBus-Lane:

```bash
SURICATA_ENGINE_POOL='fb0|pbfb_suri_a|pbfb_suri_b|/var/log/suricata-icap/eve.json|32|live'
```

Für echte Parallelität sollten mehrere Lanes eigene Interface-Paare und eigene Suricata-Instanzen bekommen.

## Erhalten wir direkte Rückmeldung von Suricata bei BLOCK?

Nicht als synchronen ICAP-Callback. Suricata entscheidet im Inline-Datenpfad. Path-B bekommt die Rückmeldung über EVE:

```text
Suricata drop/reject -> Paket wird im Datenpfad nicht kopiert/weitergeleitet
Suricata EVE alert/verdict -> Orchestrator sieht block/drop/reject und blockt ICAP
```

## Wie funktioniert Allow/Drop/Accept im Flow-Modus?

- `drop`/`reject`: Suricata kann im AF_PACKET-IPS-Modus Pakete verwerfen bzw. ablehnen. Path-B blockt, sobald ein passender EVE-Block innerhalb der Deadline erscheint.
- `allow/pass`: Es gibt keinen expliziten synchronen Accept-Callback an Path-B. Clean Traffic wird erlaubt, wenn kein Blockevent innerhalb der Deadline erscheint.
- stärkere Allow-Prüfung: `FLOWBUS_EGRESS_PROBE=1` beobachtet, ob die synthetische Request-ID die Gegenseite der FlowBus-Lane erreicht.

## Ist Signalisierung über virtA/virtB nötig?

Für BLOCK nicht zwingend, wenn EVE schnell genug korreliert. Für robustes ACCEPT/ALLOW ist ein Endpunkt-/Egress-Signal sehr sinnvoll, weil es die Aussage verbessert:

```text
kein Blockevent + egress gesehen -> starker Allow-Nachweis
kein Blockevent + kein egress gesehen -> Timeout/Fault/Drop nicht unterscheidbar
```

Alpha2/Beta implementieren deshalb den optionalen Egress-Probe-Pfad.
