# Release Notes — Path-B v8.0-beta1-r8

r8 ist ein minimal-invasiver Stabilitätsfix auf r7.

## Fixes

- EICAR-URL-Prefilter erkennt Browser-Varianten von `eicar_com2.zip` robuster.
- Suricata-EICAR-URL-Evidenzregel wurde vereinfacht, damit `rules_failed=0` erreicht wird.
- Installer kombiniert `suricata -T` nicht mehr mit einem Live-Capture-Runmode.
- Verify prüft `rules_failed` aus den neuesten EVE-Stats.
- Windows `Test-PathB-EICAR.ps1` warnt, wenn der Browser-/WinINET-Proxy nicht aktiv ist.
- Chunked ICAP-Blockbody erzeugt nur noch einen terminalen Null-Chunk.

## Erwartete Tests

```bash
sudo bash scripts/verify.sh --role icap --config /etc/icap-suricata/icap-server.env
sudo bash scripts/verify.sh --role proxy --config deployment.env --curl-test
```

```powershell
.\Set-PathB-SystemProxy.ps1
.\Test-PathB-EICAR.ps1
```

Alle vier EICAR-URLs müssen blockieren.
