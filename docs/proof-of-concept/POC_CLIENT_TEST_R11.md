# Proof of Concept — r11 Client Test Output

This proof-of-concept output confirms that the r11 package blocks the direct EICAR URLs and the browser indirection URL while allowing normal HTTP/HTTPS traffic through Squid SSL-Bump and external ICAP/Suricata FlowBus inspection.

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
Cache-Status: pathb-proxy-vm;detail=no-cache
Via: 1.1 pathb-proxy-vm (squid/6.14)
Connection: keep-alive

==> Suricata/ICAP block test
HTTP/1.1 403 Forbidden
X-Blocked-By: Proxylab-PathB-ICAP-Suricata-FlowBus
X-ICAP-Request-ID: 5416abf33c6b
Cache-Status: pathb-proxy-vm
Via: 1.1 pathb-proxy-vm (squid/6.14)
Connection: keep-alive

==> HTTPS SSL-Bump transport test without CA trust verification
HTTP/1.1 200 Connection established
HTTP/1.1 200 OK

==> HTTPS SSL-Bump trust test with Windows Root store
HTTP/1.1 200 Connection established
HTTP/1.1 200 OK

WinINET proxy enabled: 192.168.0.232:3128
CA import completed.
```

The full raw output is also embedded in `DESCRIPTION.md`.
