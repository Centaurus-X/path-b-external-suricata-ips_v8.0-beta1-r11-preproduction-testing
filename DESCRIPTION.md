# Path-B External Suricata IPS v8.0-beta1-r11 Preproduction Testing

**Repository description:** Suricata-authoritative ICAP-to-AF_PACKET FlowBus IPS architecture pattern for SSL-Bump cleartext analysis, synthetic endpoint inspection, and deterministic proxy allow/block decisions.

This repository packages the confirmed **v8.0-beta1-r11** preproduction-testing state of Path-B. The active design converts Squid ICAP REQMOD/RESPMOD transactions into synthetic cleartext TCP/HTTP flows, sends them through a FlowBus endpoint pair, lets **Suricata 8 AF_PACKET IPS** make the native security decision, and maps the correlated Suricata event back to a deterministic ICAP `allow` or `block` response.

> The wording intentionally uses **AF_PACKET**, not AF_SOCKET. AF_PACKET is the Linux packet capture/inline mode used by Suricata for this FlowBus IPS lab path.

## Current status

```text
Proxy / Squid / SSL-Bump:           OK
ICAP OPTIONS:                       OK
ICAP/Suricata services:             OK
Suricata 8.0.4:                     OK
Suricata -T:                        OK
Hyperscan support:                  OK
FlowBus live:                       OK
Suricata rules_failed:              0
EICAR direct URLs:                  blocked
EICAR browser indirection 308-b:    blocked
Normal websites:                    allowed and fast
Header privacy:                     forwarded_for delete active
ClamAV:                             disabled by default, expected lab warning
```

## Architecture

![Path-B v8.0-beta1-r11 architecture](docs/assets/system-architecture-pathb-v8-r11-current.svg)

## Install and test workflow

![Path-B v8.0-beta1-r11 workflow](docs/assets/workflow-install-test-pathb-v8-r11.svg)

## Firefox EICAR proof

![Firefox EICAR block test](docs/assets/EICAR-TEST-FireFox.png)

## Confirmed proof-of-concept output

The following output was captured from the confirmed r11 client tests.

```powershell
.\Test-PathB-EICAR.ps1
>> .\Test-PathB-Proxy.ps1
>> .\Set-PathB-SystemProxy.ps1
>> .\Install-PathB-CA.ps1
Path-B EICAR test via explicit curl proxy http://192.168.0.232:3128

==> https://secure.eicar.org/eicar.com
PASS blocked

==> https://secure.eicar.org/eicar.com.txt
PASS blocked

==> https://secure.eicar.org/eicar_com.zip
PASS blocked

==> https://secure.eicar.org/eicar_com2.zip
PASS blocked

==> https://www.eicar.org/download/308-b/?tmstv=1778950314
PASS blocked
Path-B proxy test via http://192.168.0.232:3128

==> HTTP baseline test
HTTP/1.1 200 OK
Date: Sat, 16 May 2026 17:55:13 GMT
Content-Type: text/html
Server: cloudflare
Last-Modified: Thu, 14 May 2026 20:05:43 GMT
Allow: GET, HEAD
Accept-Ranges: bytes
Age: 10772
cf-cache-status: HIT
CF-RAY: 9fcc40877d31ddee-AMS
Cache-Status: pathb-proxy-vm;detail=no-cache
Via: 1.1 pathb-proxy-vm (squid/6.14)
Connection: keep-alive

==> Suricata/ICAP block test
HTTP/1.1 403 Forbidden
Content-Type: text/html; charset=utf-8
Content-Length: 665
X-Blocked-By: Proxylab-PathB-ICAP-Suricata-FlowBus
X-ICAP-Request-ID: 5416abf33c6b
Date: Sat, 16 May 2026 17:55:13 GMT
Cache-Status: pathb-proxy-vm
Via: 1.1 pathb-proxy-vm (squid/6.14)
Connection: keep-alive

==> HTTPS SSL-Bump transport test without CA trust verification
HTTP/1.1 200 Connection established

HTTP/1.1 200 OK
Date: Sat, 16 May 2026 17:55:13 GMT
Content-Type: text/html
Server: cloudflare
Last-Modified: Thu, 14 May 2026 05:31:28 GMT
Allow: GET, HEAD
Accept-Ranges: bytes
Age: 10749
cf-cache-status: HIT
CF-RAY: 9fcc408bca5a6698-AMS
Cache-Status: pathb-proxy-vm;detail=no-cache
Via: 1.1 pathb-proxy-vm (squid/6.14)
Connection: keep-alive

==> HTTPS SSL-Bump trust test with Windows Root store
HTTP/1.1 200 Connection established

HTTP/1.1 200 OK
Date: Sat, 16 May 2026 17:55:14 GMT
Content-Type: text/html
Server: cloudflare
Last-Modified: Thu, 14 May 2026 05:31:28 GMT
Allow: GET, HEAD
Accept-Ranges: bytes
Age: 10749
cf-cache-status: HIT
CF-RAY: 9fcc408f3e6fc11c
Cache-Status: pathb-proxy-vm;detail=no-cache
Via: 1.1 pathb-proxy-vm (squid/6.14)
Connection: keep-alive

Expected block test: HTTP 403 and header X-Blocked-By: Proxylab-PathB-ICAP-Suricata
If only the trust test fails: run .\Install-PathB-CA.ps1 from the generated windows-client-kit. Windows curl uses --ssl-no-revoke because the local lab CA does not provide CRL/OCSP infrastructure.
WinINET proxy enabled: 192.168.0.232:3128
Backup: C:\Users\philo\AppData\Local\Temp\PathB-WinINET-Proxy-Backup.reg
Disable: .\Set-PathB-SystemProxy.ps1 -Disable
Importing CA into CurrentUser\Root: C:\Users\philo\Downloads\pathb-windows-client-kit\windows-client-kit\myCA.crt
Root "Vertrauenswürdige Stammzertifizierungsstellen"
Signatur stimmt mit dem öffentlichen Schlüssel überein.
Das Zertifikat "Proxylab Path-B Inspection CA" befindet sich bereits im Speicher.
CertUtil: -addstore-Befehl wurde erfolgreich ausgeführt.
CA import completed.
```

## Important documents

- `README.md` — repository overview and quickstart.
- `docs/INSTALLER_TUTORIAL_R11.md` — step-by-step installation on fresh systems.
- `docs/TEST_COMMANDS_R11.md` — verification, logging, metrics and EICAR commands.
- `docs/WORKFLOW_R11.md` — operational flow and decision model.
- `docs/ARCHITECTURE_R11.md` — current architecture details.
- `docs/proof-of-concept/POC_CLIENT_TEST_R11.md` — client proof-of-concept output.
- `docs/wiki-html/index.html` — minimal professional HTML wiki.
