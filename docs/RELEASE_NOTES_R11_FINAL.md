# Release Notes — Path-B v8.0-beta1-r11 final docs refresh

## Status

`v8.0-beta1-r11` ist der aktuell erfolgreich getestete Laborstand.

## Bestätigte Eigenschaften

- Suricata 8.0.4 läuft.
- Hyperscan-Support ist vorhanden.
- `suricata -T` ist erfolgreich.
- `rules_failed=0`.
- FlowBus-Interfaces sind vorhanden.
- ICAP OPTIONS funktioniert.
- Squid nutzt REQMOD und RESPMOD.
- Normale Webseiten laden schnell.
- Firefox blockiert alle vier direkten EICAR-Testdateien.
- PowerShell blockiert alle fünf EICAR-Testpfade inklusive `/download/308-b/`.

## Wichtige r11-Regelkorrektur

Der dynamische Browserpfad für `eicar_com2.zip` wurde durch SID `9100606` ergänzt. Zusätzlich sichert SID `9100607` Response-Filename-Fälle ab.

## Keine lokale ICAP-EICAR-Heuristik

Der aktive EICAR-Enforcement-Pfad ist Suricata-native. Die lokalen Safety-Net-Ansätze aus früheren Beta-Schritten bleiben historische Dokumentation, sind aber in r11 nicht der aktive Entscheidungsmechanismus.
