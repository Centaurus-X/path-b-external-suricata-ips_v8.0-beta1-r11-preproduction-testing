# Release Notes — v8.0-beta1-r6

## Fokus

v8.0-beta1-r6 korrigiert die EICAR-Lab-Erkennung im FlowBus-Livebetrieb und ergänzt Diagnose-/Hardening-Verbesserungen für Squid.

## Wichtigste Änderungen

- Lokaler RESPMOD-Sicherheits-Prefilter für eindeutige EICAR-/Policy-Marker.
- Kleine ZIP-Dateien werden lokal auf Marker geprüft, bevor der selektive RESPMOD-Scan sie überspringen kann.
- Neue Metriken für Prefilter- und ZIP-Erkennung.
- Squid löscht `X-Forwarded-For` gegenüber Origin-Servern.
- `localhost`-ACL wurde in `pathb_loopback` umbenannt.
- TLS-fragile Testseiten wie `csm-testcenter.org` werden in die SSL-Bump-Bypass-Liste aufgenommen.
- Neuer Test `tests/simulate-v8-local-prefilter.py`.

## Erwartetes Verhalten

- HTTP/HTTPS-Baseline bleibt erlaubt.
- Header-Trigger bleibt blockiert.
- EICAR `.txt`, `.com` und kleine `.zip`-Varianten werden blockiert.
- CSM-Testcenter sollte nicht mehr durch aktives SSL-Bump scheitern, sondern gesplice't werden.
