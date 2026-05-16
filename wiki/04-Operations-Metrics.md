# Operations and Metrics

```bash
curl -s http://<ICAP_VM_IP>:2345/healthz
curl -s http://<ICAP_VM_IP>:2345/metrics | egrep 'requests_|blocked|flowbus|eve_index|errors|fail_open|fail_closed'
sudo tail -F /var/log/suricata-icap/eve.json
sudo journalctl -u icap-suricata-server -f
```

Important v8 metrics include FlowBus build/emit/EVE wait/total timings and per-lane counters.
