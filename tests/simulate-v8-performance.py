#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Path-B v8 policy, preview and packet segmentation checks."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "icap-vm", "src")
sys.path.insert(0, SRC)

import icap_parser
import icap_suricata_server as server
import virtual_flowbus


def make_preview_message(preview_size, payload_size):
    request = b"GET / HTTP/1.1\r\nHost: example.test\r\n\r\n"
    response_header = (
        b"HTTP/1.1 200 OK\r\n"
        b"Content-Type: text/html\r\n"
        b"Content-Length: " + str(payload_size).encode("ascii") + b"\r\n\r\n"
    )
    payload = b"A" * payload_size
    preview_payload = payload[:preview_size]
    body = request + response_header
    req_off = 0
    res_off = len(request)
    res_body_off = len(body)
    chunked = (b"%x\r\n" % len(preview_payload)) + preview_payload
    if payload_size <= preview_size:
        chunked += b"\r\n0; ieof\r\n\r\n"
    else:
        chunked += b"\r\n0\r\n"
    icap_head = (
        b"RESPMOD icap://127.0.0.1:1345/respmod ICAP/1.0\r\n"
        b"Host: 127.0.0.1\r\n"
        b"Preview: " + str(preview_size).encode("ascii") + b"\r\n"
        b"X-Client-IP: 10.10.10.40\r\n"
        b"Encapsulated: req-hdr=" + str(req_off).encode("ascii") +
        b", res-hdr=" + str(res_off).encode("ascii") +
        b", res-body=" + str(res_body_off).encode("ascii") + b"\r\n\r\n"
    )
    return icap_head + body + chunked


def check_preview_cutoff():
    msg = make_preview_message(32768, 100000)
    if not server._icap_preview_cutoff_reached(msg):
        raise AssertionError("Preview cutoff was not detected")
    parsed = icap_parser.parse_icap_message(msg)
    response = icap_parser.extract_http_response_from_encapsulated(parsed["body"], parsed["encapsulated"])
    if len(response) < 32768:
        raise AssertionError("Preview response was not extracted")
    return len(msg)


def check_response_policy():
    body = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
    response = (
        b"HTTP/1.1 200 OK\r\n"
        b"Content-Type: application/octet-stream\r\n"
        b"Content-Length: " + str(len(body)).encode("ascii") + b"\r\n\r\n" + body
    )
    should_scan, reason = server._response_should_scan(response, False, True)
    if not should_scan:
        raise AssertionError("EICAR response was not classified as scan-required: %s" % reason)
    return reason


def check_flowbus_large_response():
    request = b"GET /big HTTP/1.1\r\nHost: example.test\r\n\r\n"
    response = b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\n" + (b"B" * (1024 * 1024))
    event, flow = virtual_flowbus.inspect_simulated("RESPMOD", "rid-big", request, response, "10.10.10.40", "93.184.216.34", 41000, 80)
    if event is not None:
        raise AssertionError("large clean response should not alert")
    if flow.get("packet_count", 0) < 700:
        raise AssertionError("large response was not segmented into enough packets")
    if flow.get("wire_bytes", 0) <= len(response):
        raise AssertionError("wire byte accounting is unexpectedly small")
    return flow.get("packet_count", 0), flow.get("wire_bytes", 0)


def check_reqmod_no_static_bypass_by_default():
    request = (
        b"GET /assets/app.bundle.js?v=123 HTTP/1.1\r\n"
        b"Host: example.test\r\n"
        b"User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36\r\n"
        b"Accept: application/javascript\r\n\r\n"
    )
    old_value = server.CFG.get("reqmod_static_bypass_enabled")
    server.CFG["reqmod_static_bypass_enabled"] = False
    try:
        should_bypass, reason = server._reqmod_should_bypass(request)
    finally:
        server.CFG["reqmod_static_bypass_enabled"] = old_value
    if should_bypass:
        raise AssertionError("static GET was bypassed although r9 default is Suricata-native inspection")
    return reason or "disabled"


def main():
    preview_len = check_preview_cutoff()
    bypass_reason = check_reqmod_no_static_bypass_by_default()
    reason = check_response_policy()
    packet_count, wire_bytes = check_flowbus_large_response()
    print("PASS preview_cutoff bytes=%d" % preview_len)
    print("PASS reqmod_no_static_bypass reason=%s" % bypass_reason)
    print("PASS response_policy reason=%s" % reason)
    print("PASS flowbus_large_response packets=%d wire_bytes=%d" % (packet_count, wire_bytes))


if __name__ == "__main__":
    main()
