# Path-B v8.0-beta1-r8 — minimale EICAR-/Suricata-Rule-Fixes

## Diagnose

Der r7-Laborstand ist funktional: Proxy, ICAP, SSL-Bump, REQMOD/RESPMOD und FlowBus-live arbeiten. Die Proxy-Verifikation steht bei PASS=25/WARN=1/FAIL=0. Die Windows-Curl-EICAR-Tests blockieren alle vier Testdateien.

Der verbleibende Befund war zweigeteilt:

1. Der ICAP-Installer meldete `suricata -T failed`. In den EVE-Stats war später `detect.engines[].rules_failed=1` sichtbar. Die Ursache war die r7-Suricata-Evidenzregel für EICAR-URLs, die zu komplex war und auf mindestens einem Suricata-8.0.4-Paketbuild nicht sauber geladen wurde.
2. Browser-Tests konnten anders aussehen als `Test-PathB-EICAR.ps1`, weil das PowerShell-Testskript immer einen expliziten Curl-Proxy nutzt, während der Browser den WinINET-/Browser-Proxyzustand nutzt. Nach `Set-PathB-SystemProxy.ps1 -Disable` läuft der Browser nicht mehr zwingend über Path-B.

## Änderungen

### Suricata-Regelstabilität

Die r7-EICAR-URL-Regel mit `pcre` wurde durch eine einfache, syntax-stabile HTTP-Regel ersetzt:

```suricata
drop http any any -> any any (
  msg:"PROXYLAB-ICAP EICAR testfile URL safety-net";
  flow:established,to_server;
  http.host; content:"eicar.org"; nocase;
  http.uri; content:"/eicar"; nocase;
  classtype:trojan-activity;
  metadata:proxylab_policy block, direction request;
  sid:9100602; rev:2;
)
```

Die synchrone Entscheidung bleibt im ICAP-Layer. Die Suricata-Regel dient als zusätzliche EVE-Evidenz und darf den Engine-Start nicht destabilisieren.

### ICAP URL-Prefilter

Der lokale URL-Prefilter wurde robuster:

- Host-Matching akzeptiert konfigurierte Hosts und Subdomains.
- Pfade werden mehrfach URL-dekodiert.
- Backslashes werden zu Slashes normalisiert.
- Trailing Slash, Query und Fragment werden entfernt.
- `eicar_com2.zip/`, `/download/eicar_com2.zip?source=browser` und weitere Browser-Varianten werden erkannt.

### Installer/Verify

- `suricata -T` wird nur als Konfigurations-/Regeltest ausgeführt.
- Der Installer kombiniert `-T` nicht mehr mit Live-Capture-Runmodes.
- `verify-icap-suricata.sh` prüft die neuesten EVE-Stats auf `rules_failed > 0`.

### Windows Client Kit

`Test-PathB-EICAR.ps1` meldet jetzt, wenn der Browser-/WinINET-Proxy nicht auf den Path-B-Proxy zeigt. Das verhindert die Verwechslung zwischen explizitem Curl-Test und Browser-Test.

## Erwartung

Nach r8:

```text
sudo bash scripts/verify.sh --role icap --config /etc/icap-suricata/icap-server.env
  -> ICAP OPTIONS OK
  -> healthz OK
  -> metrics OK
  -> Suricata EVE latest stats report no failed rules

Test-PathB-EICAR.ps1
  -> eicar.com PASS blocked
  -> eicar.com.txt PASS blocked
  -> eicar_com.zip PASS blocked
  -> eicar_com2.zip PASS blocked
```

Für Browser-Tests muss entweder WinINET aktiv sein:

```powershell
.\Set-PathB-SystemProxy.ps1
```

oder ein isolierter Browser mit explizitem Proxy gestartet werden:

```powershell
.\Start-PathB-Browser-Test.ps1 -StartUrl "https://secure.eicar.org/eicar_com2.zip"
```
