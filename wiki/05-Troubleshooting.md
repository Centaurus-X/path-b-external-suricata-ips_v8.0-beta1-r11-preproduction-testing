# Troubleshooting

For live FlowBus issues check interfaces first:

```bash
sudo ip -br link | egrep 'pbfb|suri'
sudo bash icap-vm/scripts/setup-flowbus-lab.sh status
sudo suricata -T -c /etc/suricata-icap/suricata-icap.yaml -l /var/log/suricata-icap
```

If clean traffic times out with egress proof, disable `FLOWBUS_EGRESS_PROBE` until packet forwarding is confirmed.
