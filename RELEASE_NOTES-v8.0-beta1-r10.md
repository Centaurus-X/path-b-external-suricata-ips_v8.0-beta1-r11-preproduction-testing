# Release Notes — v8.0-beta1-r10

r10 ist ein minimal-invasiver Stabilisierungspatch für den r9-FlowBus-Livepfad.

## Fixes

- `FLOWBUS_NO_EGRESS_POLICY` Default von `block` auf `allow` geändert.
- `FLOWBUS_EGRESS_GRACE_MS` Default von `15` auf `150` erhöht.
- `FLOWBUS_EGRESS_ACCEPT_METHODS=REQMOD` ergänzt.
- No-Egress wird nicht mehr als harte Suricata-Drop-Evidenz gewertet, außer dies wird explizit konfiguriert.
- Suricata-Testregeln auf robuste Raw-Payload-Regeln umgestellt.
- EICAR-URL-Regeln für alle vier öffentlichen Testdateien explizit ergänzt.
- Dokumentation für FlowBus-No-Egress aktualisiert.

## Erwartung

- Normale Webseiten: allow.
- Header-Blocktest: block via Suricata SID `9100599`.
- EICAR: block via Suricata SID `9100600` bis `9100605`.
- `rules_failed` sollte `0` sein.
