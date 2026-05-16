# Path-B v8.0-beta1-r5 — Runtime- und Verify-Hardening

## Diagnose

r4 behebt den Suricata-8-Paketkonflikt und die FlowBus-Grundinstallation. Im anschließenden Lab-Test blieben zwei voneinander unabhängige Meldungen sichtbar:

1. `nc: getaddrinfo for host "auto" port 1345` beim ICAP-OPTIONS-Test.
2. Vereinzelte Squid-Meldungen `failure while accepting a TLS connection ... TLS_IO_ERR` auf Port `3128`.

## Fehler 1: ICAP-Verify mit Host `auto`

Ursache: `deployment.env` enthält absichtlich generische Werte wie `ICAP_BIND=auto` und `HEALTH_BIND=auto`. Der Installer löst diese Werte korrekt in der installierten Runtime-Umgebung `/etc/icap-suricata/icap-server.env` auf. Der direkte Verify-Aufruf mit `--config deployment.env` verwendete in r4 jedoch noch den ungelösten Wert `auto` für den Netcat-Test.

Korrektur in r5:

- `icap-vm/scripts/verify-icap-suricata.sh` löst `ICAP_BIND=auto` jetzt robust über `PATHB_SURICATA_IP`, danach über die lokale Interface-Erkennung und zuletzt über `127.0.0.1` auf.
- `HEALTH_BIND=auto` wird entsprechend aufgelöst.
- ICAP-OPTIONS-Fehler enthalten nun Host, Port und eine kurze Antwort-/Fehlerdiagnose.
- `icap-vm/src/icap_suricata_server.py` akzeptiert `auto` defensiv auch bei direktem Start mit einer Deployment-Datei.

## Fehler 2: Squid TLS_IO_ERR

Diese Meldung ist nicht automatisch ein Path-B-/ICAP-Fehler. Sie entsteht typischerweise, wenn ein Client die TLS-Verbindung beim SSL-Bump abbricht. Häufige Ursachen:

- Client nutzt versehentlich `https://192.168.0.232:3128` als Proxy-URL statt `http://192.168.0.232:3128`.
- Der Browser oder Client vertraut der Path-B-Inspection-CA noch nicht und bricht die TLS-Verbindung ab.
- Ein Testprogramm öffnet eine TLS-Verbindung auf dem expliziten Proxy-Port, ohne ein korrektes HTTP-CONNECT-Verfahren zu verwenden.

Korrekte Tests:

```bash
curl -v -x http://192.168.0.232:3128 http://example.com/
curl -vk -x http://192.168.0.232:3128 https://example.com/
```

Falsch für den expliziten Proxy-Test:

```bash
curl -v -x https://192.168.0.232:3128 https://example.com/
```

## Empfehlung nach r5-Update

Auf der ICAP/Suricata-VM:

```bash
sudo bash scripts/install.sh \
  --role icap \
  --config deployment.env \
  --install-suricata-repo \
  --clean-install \
  --setup-flowbus-lab

sudo bash scripts/verify.sh --role icap --config deployment.env
```

Auf der Proxy-VM:

```bash
sudo systemctl restart squid
sudo bash scripts/verify.sh --role proxy --config deployment.env --curl-test
```

Wenn Squid vorher den ICAP-Service suspendiert hatte, ist der Squid-Restart nach erfolgreichem ICAP-Start wichtig.
