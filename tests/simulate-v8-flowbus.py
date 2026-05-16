#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Path-B v8.0 FlowBus simulation and latency benchmark.

This test intentionally does not use Suricata file-queue mode, systemd or real Linux
interfaces. It verifies the v8 orchestrator contract, FlowBus packet model,
policy verdicts and relative local throughput.
"""
import os
import statistics
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "icap-vm", "src")
sys.path.insert(0, SRC)

import icap_suricata_server as server
import virtual_flowbus

REQUEST = b"POST /api/submit HTTP/1.1\r\nHost: example.test\r\nUser-Agent: PathBTest/1.0\r\nContent-Length: 4\r\n\r\nPING"
CLEAN_RESPONSE = b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: 5\r\n\r\nclean"
MONITOR_REQUEST = b"GET / HTTP/1.1\r\nHost: example.test\r\nX-Proxylab-Monitor: icap-audit\r\n\r\n"
EICAR_BODY = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
EICAR_RESPONSE = b"HTTP/1.1 200 OK\r\nContent-Type: application/octet-stream\r\nContent-Length: " + str(len(EICAR_BODY)).encode("ascii") + b"\r\n\r\n" + EICAR_BODY
SRC_IP = "10.10.10.40"
DST_IP = "93.184.216.34"
DST_PORT = 80


def percentile(values, pct):
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = int(round((len(ordered) - 1) * pct / 100.0))
    return ordered[idx]


def configure_flowbus_sim():
    server.CFG["analysis_backend"] = "flowbus-sim"
    server.CFG["flowbus_egress_probe"] = False
    server.CFG["flowbus_simulation_fallback"] = False


def check_flowbus_packet_model():
    event, flow = virtual_flowbus.inspect_simulated("RESPMOD", "rid-clean", REQUEST, CLEAN_RESPONSE, SRC_IP, DST_IP, 41000, DST_PORT)
    if event is not None:
        raise AssertionError("clean FlowBus response returned alert")
    if flow.get("packet_count", 0) <= 5:
        raise AssertionError("clean FlowBus packet count too small")
    if b"X-PathB-Request-ID: rid-clean" not in flow.get("response_bytes", b""):
        raise AssertionError("FlowBus response does not contain injected request id")
    return flow


def check_orchestrator_verdicts():
    configure_flowbus_sim()
    clean = server.inspect_http("RESPMOD", REQUEST, CLEAN_RESPONSE, SRC_IP, DST_IP, 41000, DST_PORT, request_id="clean")
    if clean.get("status") != "allow":
        raise AssertionError("clean response was not allowed: %r" % clean)
    blocked = server.inspect_http("RESPMOD", REQUEST, EICAR_RESPONSE, SRC_IP, DST_IP, 41001, DST_PORT, request_id="eicar")
    if blocked.get("status") != "block":
        raise AssertionError("EICAR response was not blocked: %r" % blocked)
    if blocked.get("event", {}).get("alert", {}).get("signature_id") != 9100600:
        raise AssertionError("unexpected block sid: %r" % blocked.get("event"))
    monitor = server.inspect_http("REQMOD", MONITOR_REQUEST, b"", SRC_IP, DST_IP, 41002, DST_PORT, request_id="monitor")
    if monitor.get("status") != "allow" or monitor.get("event") is None:
        raise AssertionError("monitor request should be allowed with log-only alert: %r" % monitor)
    return clean, blocked, monitor


def worker(total, port_base, response_bytes, latencies, blocked_count):
    for item in range(total):
        port = 41000 + ((port_base + item) % 20000)
        start = time.perf_counter()
        result = server.inspect_http("RESPMOD", REQUEST, response_bytes, SRC_IP, DST_IP, port, DST_PORT)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        latencies.append(elapsed_ms)
        if result.get("status") == "block":
            blocked_count.append(1)


def run_backend(name, total_requests, workers, response_bytes):
    latencies = []
    blocked_count = []
    threads = []
    per_worker = total_requests // workers
    remainder = total_requests % workers
    start = time.perf_counter()
    for idx in range(workers):
        count = per_worker + (1 if idx < remainder else 0)
        thread = threading.Thread(target=worker, args=(count, idx * 1000, response_bytes, latencies, blocked_count))
        thread.start()
        threads.append(thread)
    for thread in threads:
        thread.join()
    elapsed = time.perf_counter() - start
    return {
        "backend": name,
        "requests": len(latencies),
        "workers": workers,
        "elapsed_s": elapsed,
        "throughput_rps": len(latencies) / elapsed if elapsed > 0 else 0.0,
        "p50_ms": statistics.median(latencies) if latencies else 0.0,
        "p95_ms": percentile(latencies, 95),
        "p99_ms": percentile(latencies, 99),
        "max_ms": max(latencies) if latencies else 0.0,
        "blocked": len(blocked_count),
    }


def print_result(result):
    print(
        "RESULT backend=%s requests=%d workers=%d elapsed_s=%.4f throughput_rps=%.1f p50_ms=%.3f p95_ms=%.3f p99_ms=%.3f max_ms=%.3f blocked=%d" % (
            result["backend"],
            result["requests"],
            result["workers"],
            result["elapsed_s"],
            result["throughput_rps"],
            result["p50_ms"],
            result["p95_ms"],
            result["p99_ms"],
            result["max_ms"],
            result["blocked"],
        )
    )


def main():
    flow = check_flowbus_packet_model()
    clean, blocked, monitor = check_orchestrator_verdicts()
    print("PASS flowbus_packet_model packets=%d payload_bytes=%d wire_bytes=%d" % (flow.get("packet_count", 0), flow.get("payload_bytes", 0), flow.get("wire_bytes", 0)))
    print("PASS orchestrator_verdicts clean=%s block=%s monitor=%s" % (clean.get("status"), blocked.get("status"), monitor.get("status")))
    clean_result = run_backend("flowbus-sim-clean", total_requests=320, workers=32, response_bytes=CLEAN_RESPONSE)
    block_result = run_backend("flowbus-sim-eicar", total_requests=64, workers=8, response_bytes=EICAR_RESPONSE)
    print_result(clean_result)
    print_result(block_result)
    if clean_result["requests"] != 320:
        raise AssertionError("clean benchmark did not execute all requests")
    if block_result["blocked"] != block_result["requests"]:
        raise AssertionError("EICAR FlowBus simulation did not block all requests")
    print("PASS v8_flowbus_sim throughput_rps=%.1f p95_ms=%.3f" % (clean_result["throughput_rps"], clean_result["p95_ms"]))


if __name__ == "__main__":
    main()
