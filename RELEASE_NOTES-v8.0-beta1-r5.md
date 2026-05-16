# Release Notes — Path-B v8.0-beta1-r5

## Fokus

r5 härtet die Runtime- und Verify-Logik nach den ersten erfolgreichen r4-Lab-Installationen.

## Änderungen

- ICAP-Verify löst `ICAP_BIND=auto` und `HEALTH_BIND=auto` jetzt robust auf.
- ICAP-OPTIONS-Fehler zeigen nun Host, Port und kurze Antwortdiagnose.
- Proxy-Verify zeigt ICAP-OPTIONS-Fehler ebenfalls mit Host, Port und Response-Auszug.
- ICAP-Server-Python-Code behandelt `auto` defensiv auch bei direktem Start mit `deployment.env`.
- `ALLOWED_CLIENTS=auto` wird im Python-Server defensiv aus `PATHB_PROXY_IP`, `PATHB_SURICATA_IP` und `127.0.0.1` abgeleitet.
- Dokumentation ergänzt zur Einordnung von Squid `TLS_IO_ERR` bei SSL-Bump.

## Bewertung

`nc: getaddrinfo for host "auto" port 1345` war ein Verify-/Konfigauflösungsfehler, kein FlowBus- oder Suricata-Fehler. Die vereinzelten Squid-`TLS_IO_ERR`-Meldungen sind in vielen Testfällen Client-/CA-/Proxy-Scheme-bedingt und nicht automatisch kritisch.
