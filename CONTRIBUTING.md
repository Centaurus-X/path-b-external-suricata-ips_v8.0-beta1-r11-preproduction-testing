# Contributing

Thank you for your interest in Path-B.

This project is source-available under the Path-B Community Lab License v1.0. It is not an OSI-approved open-source project. Pull requests, forks, redistributions and derivative works are governed by `LICENSE.md`.

## High-value issue reports

Please include:

- Path-B version,
- Ubuntu version,
- Squid version,
- Suricata version,
- role: proxy or ICAP/Suricata,
- sanitized `deployment.env`,
- relevant sanitized logs,
- exact command sequence,
- expected result and actual result.

Do not include generated CAs, private keys, credentials, production traffic, personal data or customer data.

## Local validation

```bash
bash -n scripts/*.sh icap-vm/scripts/*.sh proxy-vm/scripts/*.sh tests/*.sh
python3 -m compileall -q icap-vm/src tests
bash tests/run-all-tests.sh --local-sim
```

## Runtime validation

```bash
sudo bash scripts/verify.sh --role icap --config /etc/icap-suricata/icap-server.env
sudo bash scripts/verify.sh --role proxy --config deployment.env --curl-test
```

## Coding constraints

- Keep the active path Suricata-authoritative.
- Avoid local ICAP heuristics for EICAR/ZIP/URL enforcement.
- Keep REQMOD and RESPMOD semantics deterministic.
- Do not reintroduce file-based PCAP queue analysis.
