#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Path-B v8.0 Virtual FlowBus.

Creates synthetic TCP/HTTP flows as packet bytes and in-memory flow records.
This module is intentionally free of any legacy capture-file logic. The same flow record
can be used by the simulation backend, the AF_PACKET live emitter, and the
local tests.
"""
import os
import time

import community_id as cid_mod
import packet_builder

DEFAULT_VIRTUAL_CLIENT_IP = "10.254.8.10"
DEFAULT_VIRTUAL_SERVER_IP = "10.254.8.20"
DEFAULT_SCAN_MARKERS = (
    b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE",
    b"PROXYLAB-ICAP-RESPONSE-TRIGGER",
    b"X-Proxylab-Test: icap-suricata-trigger",
    b"/eicar",
    b"/download/308-b",
    b"eicar_com2.zip",
)
DEFAULT_MONITOR_MARKERS = (
    b"X-Proxylab-Monitor: icap-audit",
)


def _safe_bytes(value):
    if value is None:
        return b""
    if isinstance(value, bytes):
        return value
    return str(value).encode("utf-8", errors="replace")


def _safe_header_value(value):
    text = str(value or "").replace("\r", " ").replace("\n", " ").strip()
    if not text:
        return "unknown"
    allowed = []
    for char in text:
        code = ord(char)
        if 32 <= code <= 126:
            allowed.append(char)
        else:
            allowed.append("_")
    return "".join(allowed)[:128]


def _env_marker_tuple(name, default):
    raw = os.environ.get(name, "")
    if not raw.strip():
        return default
    values = []
    for item in raw.split(","):
        value = item.strip()
        if value:
            values.append(value.encode("utf-8", errors="replace"))
    return tuple(values) if values else default


def scan_markers():
    return _env_marker_tuple("FLOWBUS_BLOCK_MARKERS", DEFAULT_SCAN_MARKERS)


def monitor_markers():
    return _env_marker_tuple("FLOWBUS_MONITOR_MARKERS", DEFAULT_MONITOR_MARKERS)


def inject_pathb_header(http_bytes, request_id):
    payload = _safe_bytes(http_bytes)
    if not payload:
        return payload
    marker = b"X-PathB-Request-ID: " + _safe_header_value(request_id).encode("ascii", errors="replace") + b"\r\n"
    first_line, sep, rest = payload.partition(b"\r\n")
    if not sep:
        return payload
    header_limit = rest.split(b"\r\n\r\n", 1)[0]
    if b"X-PathB-Request-ID:" in header_limit:
        return payload
    return first_line + sep + marker + rest


def flow_end_marker(request_id):
    return b"\r\nX-PathB-Flow-End-ID: " + _safe_header_value(request_id).encode("ascii", errors="replace") + b"\r\n"


def append_flow_end_marker(payload, request_id):
    return _safe_bytes(payload) + flow_end_marker(request_id)


def build_flow_identity(method, request_id, src_ip, dst_ip, src_port, dst_port):
    community_id = cid_mod.community_id_v1(src_ip, dst_ip, src_port, dst_port, proto=6, seed=0)
    flow_key = "%s:%s:%d->%s:%d" % (method, src_ip, int(src_port), dst_ip, int(dst_port))
    return {
        "method": method,
        "request_id": _safe_header_value(request_id),
        "src_ip": src_ip,
        "dst_ip": dst_ip,
        "src_port": int(src_port),
        "dst_port": int(dst_port),
        "community_id": community_id,
        "flow_key": flow_key,
        "created_monotonic": time.monotonic(),
    }


def _append_packet(out, direction, packet, payload_len, seq, ack, flags):
    out.append({
        "direction": direction,
        "wire_len": len(packet),
        "payload_len": payload_len,
        "seq": int(seq),
        "ack": int(ack),
        "flags": int(flags),
        "packet": packet,
    })


def build_virtual_packets(src_ip, dst_ip, src_port, dst_port, request_bytes, response_bytes=b""):
    packets = []
    seq_c = 1000
    seq_s = 2000
    ack_c = 0
    ack_s = 0

    syn = packet_builder.build_packet(src_ip, dst_ip, src_port, dst_port, seq_c, 0, packet_builder.TCP_SYN, direction="to_server")
    _append_packet(packets, "to_server", syn, 0, seq_c, 0, packet_builder.TCP_SYN)
    seq_c += 1
    ack_s = seq_c

    syn_ack = packet_builder.build_packet(dst_ip, src_ip, dst_port, src_port, seq_s, ack_s, packet_builder.TCP_SYN | packet_builder.TCP_ACK, direction="to_client")
    _append_packet(packets, "to_client", syn_ack, 0, seq_s, ack_s, packet_builder.TCP_SYN | packet_builder.TCP_ACK)
    seq_s += 1
    ack_c = seq_s

    ack = packet_builder.build_packet(src_ip, dst_ip, src_port, dst_port, seq_c, ack_c, packet_builder.TCP_ACK, direction="to_server")
    _append_packet(packets, "to_server", ack, 0, seq_c, ack_c, packet_builder.TCP_ACK)

    for chunk in packet_builder.iter_chunks(_safe_bytes(request_bytes), packet_builder.tcp_mss()):
        packet = packet_builder.build_packet(src_ip, dst_ip, src_port, dst_port, seq_c, ack_c, packet_builder.TCP_PSH | packet_builder.TCP_ACK, chunk, direction="to_server")
        _append_packet(packets, "to_server", packet, len(chunk), seq_c, ack_c, packet_builder.TCP_PSH | packet_builder.TCP_ACK)
        seq_c += len(chunk)
        ack_s = seq_c

    ack_req = packet_builder.build_packet(dst_ip, src_ip, dst_port, src_port, seq_s, ack_s, packet_builder.TCP_ACK, direction="to_client")
    _append_packet(packets, "to_client", ack_req, 0, seq_s, ack_s, packet_builder.TCP_ACK)

    for chunk in packet_builder.iter_chunks(_safe_bytes(response_bytes), packet_builder.tcp_mss()):
        packet = packet_builder.build_packet(dst_ip, src_ip, dst_port, src_port, seq_s, ack_s, packet_builder.TCP_PSH | packet_builder.TCP_ACK, chunk, direction="to_client")
        _append_packet(packets, "to_client", packet, len(chunk), seq_s, ack_s, packet_builder.TCP_PSH | packet_builder.TCP_ACK)
        seq_s += len(chunk)
        ack_c = seq_s

    if response_bytes:
        ack_resp = packet_builder.build_packet(src_ip, dst_ip, src_port, dst_port, seq_c, ack_c, packet_builder.TCP_ACK, direction="to_server")
        _append_packet(packets, "to_server", ack_resp, 0, seq_c, ack_c, packet_builder.TCP_ACK)

    fin_c = packet_builder.build_packet(src_ip, dst_ip, src_port, dst_port, seq_c, ack_c, packet_builder.TCP_FIN | packet_builder.TCP_ACK, direction="to_server")
    _append_packet(packets, "to_server", fin_c, 0, seq_c, ack_c, packet_builder.TCP_FIN | packet_builder.TCP_ACK)
    seq_c += 1

    fin_s = packet_builder.build_packet(dst_ip, src_ip, dst_port, src_port, seq_s, seq_c, packet_builder.TCP_FIN | packet_builder.TCP_ACK, direction="to_client")
    _append_packet(packets, "to_client", fin_s, 0, seq_s, seq_c, packet_builder.TCP_FIN | packet_builder.TCP_ACK)
    return packets


def _default_response_request(request_id):
    return inject_pathb_header(
        b"GET / HTTP/1.1\r\nHost: pathb-flowbus.local\r\n\r\n",
        request_id,
    )


def build_flow_record(method, request_id, request_bytes, response_bytes, src_ip, dst_ip, src_port, dst_port):
    safe_method = str(method or "REQMOD").upper()
    if safe_method == "RESPMOD":
        synthetic_request = inject_pathb_header(request_bytes, request_id) if request_bytes else _default_response_request(request_id)
        synthetic_response = append_flow_end_marker(inject_pathb_header(response_bytes, request_id), request_id)
    else:
        synthetic_request = append_flow_end_marker(inject_pathb_header(request_bytes, request_id), request_id)
        synthetic_response = b""
    identity = build_flow_identity(safe_method, request_id, src_ip, dst_ip, src_port, dst_port)
    identity["egress_marker"] = _safe_header_value(request_id)
    packets = build_virtual_packets(src_ip, dst_ip, src_port, dst_port, synthetic_request, synthetic_response)
    payload_bytes = sum(packet.get("payload_len", 0) for packet in packets)
    wire_bytes = sum(packet.get("wire_len", 0) for packet in packets)
    return {
        "identity": identity,
        "request_bytes": synthetic_request,
        "response_bytes": synthetic_response,
        "packets": packets,
        "packet_count": len(packets),
        "payload_bytes": payload_bytes,
        "wire_bytes": wire_bytes,
        "created_monotonic": time.monotonic(),
    }


def emit_to_sink(flow_record, sink_func):
    emitted = 0
    for packet in flow_record.get("packets", ()):
        sink_func(flow_record, packet)
        emitted += 1
    return emitted


def null_sink(flow_record, packet):
    del flow_record
    del packet
    return None


def _first_marker(payload, markers):
    haystack = _safe_bytes(payload)
    for marker in markers:
        if marker in haystack:
            return marker
    return None


def simulated_alert_for_flow(flow_record):
    identity = flow_record.get("identity", {})
    request = flow_record.get("request_bytes", b"")
    response = flow_record.get("response_bytes", b"")
    marker = _first_marker(request, scan_markers())
    direction = "request"
    sid = 9100599
    signature = "PROXYLAB-V8 FLOWBUS request marker"
    action = "blocked"
    verdict = {"action": "drop"}
    if marker is not None:
        request_lower = request.lower()
        marker_lower = marker.lower()
        if marker_lower.startswith(b"/eicar"):
            sid = 9100602
            if b"/eicar.com.txt" in request_lower:
                sid = 9100603
            elif b"/eicar_com.zip" in request_lower:
                sid = 9100604
            elif b"/eicar_com2.zip" in request_lower:
                sid = 9100605
            signature = "PROXYLAB-V8 FLOWBUS EICAR URL raw payload"
        elif b"/download/308-b" in request_lower and b"eicar.org" in request_lower:
            sid = 9100606
            signature = "PROXYLAB-V8 FLOWBUS EICAR browser URL raw payload"
    if marker is None:
        marker = _first_marker(response, scan_markers())
        direction = "response"
        response_lower = response.lower()
        if b"eicar_com2.zip" in response_lower:
            sid = 9100607
            signature = "PROXYLAB-V8 FLOWBUS EICAR response filename raw payload"
        else:
            sid = 9100600
            signature = "PROXYLAB-V8 FLOWBUS response marker"
    if marker is None:
        marker = _first_marker(request, monitor_markers())
        direction = "request"
        sid = 9101530
        signature = "PROXYLAB-V8 FLOWBUS monitor marker"
        action = "allowed"
        verdict = {"action": "alert"}
    if marker is None:
        return None
    return {
        "event_type": "alert",
        "community_id": identity.get("community_id"),
        "src_ip": identity.get("src_ip"),
        "dest_ip": identity.get("dst_ip"),
        "src_port": identity.get("src_port"),
        "dest_port": identity.get("dst_port"),
        "direction": direction,
        "pathb_request_id": identity.get("request_id"),
        "flowbus": {
            "flow_key": identity.get("flow_key"),
            "packet_count": flow_record.get("packet_count", 0),
            "payload_bytes": flow_record.get("payload_bytes", 0),
            "wire_bytes": flow_record.get("wire_bytes", 0),
            "simulated": True,
        },
        "alert": {
            "signature_id": sid,
            "signature": signature,
            "severity": 1,
            "action": action,
            "metadata": {
                "proxylab_policy": ["block" if action == "blocked" else "monitor"],
                "pathb_backend": ["flowbus-sim"],
            },
        },
        "verdict": verdict,
    }


def inspect_simulated(method, request_id, request_bytes, response_bytes, src_ip, dst_ip, src_port, dst_port):
    flow = build_flow_record(method, request_id, request_bytes, response_bytes, src_ip, dst_ip, src_port, dst_port)
    emit_to_sink(flow, null_sink)
    return simulated_alert_for_flow(flow), flow
