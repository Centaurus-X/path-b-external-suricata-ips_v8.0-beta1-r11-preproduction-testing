# Path-B v8.0-beta1-r11 — Test-Kommandos

## ICAP/Suricata-VM

### Basisstatus

```bash
suricata -V
sudo suricata -T -c /etc/suricata-icap/suricata-icap.yaml
ip -br link | grep -E 'pbfb|ens18|lo'
sudo systemctl status icap-suricata-engine icap-suricata-server --no-pager -l
```

### ICAP und Health

```bash
printf 'OPTIONS icap://192.168.0.236:1345/reqmod ICAP/1.0\r\nHost: 192.168.0.236\r\nEncapsulated: null-body=0\r\n\r\n' \
  | nc -w 3 192.168.0.236 1345

curl -s http://192.168.0.236:2345/healthz
curl -s http://192.168.0.236:2345/metrics | head -120
```

### Regeln prüfen

```bash
sudo grep -nE '9100600|9100602|9100603|9100604|9100605|9100606|9100607|EICAR' \
  /etc/suricata-icap/rules/icap-cleartext.rules
```

### Logs live beobachten

```bash
sudo journalctl -u icap-suricata-server -f
sudo journalctl -u icap-suricata-engine -f
sudo tail -F /var/log/suricata-icap/eve.json /var/log/suricata-icap/fast.log
```

### EICAR-Evidenz suchen

```bash
sudo grep -aE '9100600|9100602|9100603|9100604|9100605|9100606|9100607|EICAR|Drop' \
  /var/log/suricata-icap/fast.log \
  | tail -n 80

sudo grep -aE '9100600|9100602|9100603|9100604|9100605|9100606|9100607|EICAR' \
  /var/log/suricata-icap/eve.json \
  | tail -n 80 \
  | jq .
```

## Proxy-VM

### Squid und ICAP prüfen

```bash
sudo squid -k parse
sudo systemctl status squid --no-pager -l
sudo bash scripts/verify.sh --role proxy --config deployment.env --curl-test
```

### Expliziter Proxy-Test

```bash
curl -vk \
  -x http://192.168.0.232:3128 \
  https://example.com/ \
  -D - \
  -o /tmp/example.html
```

### EICAR Direkt-Tests über Proxy

```bash
for url in \
  https://secure.eicar.org/eicar.com \
  https://secure.eicar.org/eicar.com.txt \
  https://secure.eicar.org/eicar_com.zip \
  https://secure.eicar.org/eicar_com2.zip \
  'https://www.eicar.org/download/308-b/?tmstv=1778950314'
do
  echo "==> $url"
  curl -sk \
    -x http://192.168.0.232:3128 \
    "$url" \
    -D - \
    -o /tmp/pathb-eicar-test.out \
    | sed -n '1,20p'
done
```

Erwartung für jeden EICAR-Test:

```text
HTTP/1.1 403 Forbidden
X-Blocked-By: Proxylab-PathB-ICAP-Suricata-FlowBus
```

### Squid-Logs

```bash
sudo tail -n 200 /var/log/squid/access.log
sudo tail -n 200 /var/log/squid/cache.log

sudo grep -aEi 'ICAP|REQMOD|RESPMOD|secure.eicar|eicar|TLS|ERR_|DENIED' \
  /var/log/squid/cache.log \
  | tail -n 200
```

## Windows-Client

```powershell
.\Install-PathB-CA.ps1
.\Set-PathB-SystemProxy.ps1
.\Test-PathB-Proxy.ps1
.\Test-PathB-EICAR.ps1
```

Erwartung:

```text
HTTP baseline test:                         200 OK
Suricata/ICAP block test:                   403 Forbidden
HTTPS SSL-Bump transport test:              200 OK
HTTPS SSL-Bump trust test:                  200 OK
Alle EICAR-Tests:                           PASS blocked
```
