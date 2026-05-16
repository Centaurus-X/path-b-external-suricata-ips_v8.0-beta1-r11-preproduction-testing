# Operations and Metrics — Path-B v8.0-beta1-r3

## Services

```bash
systemctl status icap-suricata-engine.service
systemctl status icap-suricata-server.service
journalctl -u icap-suricata-engine -f
journalctl -u icap-suricata-server -f
```

## Health

```bash
curl -s http://<ICAP_VM_IP>:2345/healthz
```

Expected:

```json
{"healthy":true,"backend":"flowbus-live","engine_pool_size":1,"eve_index":true}
```

## Metrics

```bash
curl -s http://<ICAP_VM_IP>:2345/metrics | egrep 'requests_|blocked|flowbus|eve_index|errors|fail_open|fail_closed'
```

## FlowBus lab topology

```bash
sudo bash icap-vm/scripts/setup-flowbus-lab.sh status
sudo ip -br link | egrep 'pbfb|suri'
```

## Logs

```bash
sudo tail -F /var/log/suricata-icap/eve.json
sudo tail -F /var/log/suricata-icap/suricata.log
sudo tail -F /var/log/icap-suricata/server.log
```

## Safe first-run settings

```bash
FAIL_CLOSED=0
FLOWBUS_EGRESS_PROBE=0
FLOWBUS_SIMULATION_FALLBACK=0
LOG_MONITOR_ALERTS=1
LATENCY_SAMPLE_EVERY=100
```
