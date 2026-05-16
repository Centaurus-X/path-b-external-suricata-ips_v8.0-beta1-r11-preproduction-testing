#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "icap-vm", "src")
sys.path.insert(0, SRC)

import icap_suricata_server as server

SRC_IP = "10.10.10.40"
DST_IP = "93.184.216.34"
DST_PORT = 80
REQ_EICAR_DIRECT = b"GET /eicar_com2.zip HTTP/1.1\r\nHost: secure.eicar.org\r\n\r\n"
REQ_EICAR_BROWSER = b"GET /download/308-b/?tmstv=1778950314 HTTP/1.1\r\nHost: www.eicar.org\r\n\r\n"
REQ_CLEAN = b"GET /index.html HTTP/1.1\r\nHost: example.test\r\n\r\n"
RES_CLEAN = b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: 5\r\n\r\nclean"
EICAR = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
RES_EICAR = b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: " + str(len(EICAR)).encode("ascii") + b"\r\n\r\n" + EICAR
RES_EICAR_FILENAME = b"HTTP/1.1 200 OK\r\nContent-Type: application/zip\r\nContent-Disposition: attachment; filename=eicar_com2.zip\r\nContent-Length: 0\r\n\r\n"

server.CFG["analysis_backend"] = "flowbus-sim"
server.CFG["flowbus_egress_probe"] = False

direct_block = server.inspect_http("REQMOD", REQ_EICAR_DIRECT, b"", SRC_IP, DST_IP, 41020, DST_PORT, request_id="eicar-url-direct")
browser_block = server.inspect_http("REQMOD", REQ_EICAR_BROWSER, b"", SRC_IP, DST_IP, 41021, DST_PORT, request_id="eicar-url-browser")
body_block = server.inspect_http("RESPMOD", REQ_CLEAN, RES_EICAR, SRC_IP, DST_IP, 41022, DST_PORT, request_id="eicar-body")
filename_block = server.inspect_http("RESPMOD", REQ_CLEAN, RES_EICAR_FILENAME, SRC_IP, DST_IP, 41023, DST_PORT, request_id="eicar-filename")
clean = server.inspect_http("RESPMOD", REQ_CLEAN, RES_CLEAN, SRC_IP, DST_IP, 41024, DST_PORT, request_id="clean")

if direct_block.get("status") != "block" or direct_block.get("event", {}).get("alert", {}).get("signature_id") != 9100605:
    raise SystemExit("direct EICAR URL was not blocked by simulated Suricata-native FlowBus: %r" % direct_block)
if browser_block.get("status") != "block" or browser_block.get("event", {}).get("alert", {}).get("signature_id") != 9100606:
    raise SystemExit("browser EICAR URL was not blocked by simulated Suricata-native FlowBus: %r" % browser_block)
if body_block.get("status") != "block" or body_block.get("event", {}).get("alert", {}).get("signature_id") != 9100600:
    raise SystemExit("EICAR body was not blocked by simulated Suricata-native FlowBus: %r" % body_block)
if filename_block.get("status") != "block" or filename_block.get("event", {}).get("alert", {}).get("signature_id") != 9100607:
    raise SystemExit("EICAR response filename was not blocked by simulated Suricata-native FlowBus: %r" % filename_block)
if clean.get("status") != "allow":
    raise SystemExit("clean flow was not allowed: %r" % clean)

print("PASS suricata-native-sim direct_sid=%s browser_sid=%s body_sid=%s filename_sid=%s clean=%s" % (
    direct_block.get("event", {}).get("alert", {}).get("signature_id"),
    browser_block.get("event", {}).get("alert", {}).get("signature_id"),
    body_block.get("event", {}).get("alert", {}).get("signature_id"),
    filename_block.get("event", {}).get("alert", {}).get("signature_id"),
    clean.get("status"),
))
