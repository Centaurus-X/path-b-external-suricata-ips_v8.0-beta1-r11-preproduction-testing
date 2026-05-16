# Installation

```bash
bash scripts/init-config.sh --proxy-ip 192.168.0.232 --icap-ip 192.168.0.236 --gateway-ip 192.168.0.12 --client-ip 192.168.0.233 --force
sudo bash scripts/install.sh --role icap --config deployment.env --install-suricata-repo --purge-old-suricata --reinstall-suricata --setup-flowbus-lab
sudo bash scripts/install.sh --role proxy --config deployment.env
```

Verify:

```bash
sudo bash scripts/verify.sh --role icap --config deployment.env
sudo bash scripts/verify.sh --role proxy --config deployment.env --curl-test
```
