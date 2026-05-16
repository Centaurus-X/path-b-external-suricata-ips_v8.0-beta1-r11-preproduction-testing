#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Path-B v8.0 FlowBus live helpers.

The preferred r9 live path emits synthetic Ethernet frames from the endpoint
network namespaces into Suricata's AF_PACKET IPS pair. This matches the real
Layer-2 direction:

  pbfb-client:pbfb_a0 -> pbfb_suri_a -> Suricata -> pbfb_suri_b -> pbfb-server:pbfb_b0

The older host-interface injection mode is still available for compatibility,
but the installer uses netns-endpoint mode by default.
"""
import os
import select
import socket
import threading
import time

ETH_P_ALL = 0x0003


def _safe_iface(value):
    return str(value or "").strip()


def _safe_netns(value):
    text = str(value or "").strip()
    if not text:
        return ""
    return os.path.basename(text)


def packet_markers(request_id):
    text = str(request_id or "").replace("\r", " ").replace("\n", " ").strip()
    if not text:
        text = "unknown"
    encoded = text.encode("ascii", errors="replace")
    return (
        b"X-PathB-Flow-End-ID: " + encoded,
        b"X-PathB-Request-ID: " + encoded,
    )


def packet_marker(request_id):
    return packet_markers(request_id)[0]


def iface_exists(iface):
    name = _safe_iface(iface)
    if not name:
        return False
    try:
        socket.if_nametoindex(name)
        return True
    except OSError:
        return False


def _netns_path(netns):
    name = _safe_netns(netns)
    if not name:
        return ""
    return os.path.join("/run/netns", name)


def netns_exists(netns):
    path = _netns_path(netns)
    return bool(path and os.path.exists(path))


def _open_socket_bound(iface, bind_proto=ETH_P_ALL):
    name = _safe_iface(iface)
    if not name:
        raise OSError("empty FlowBus interface name")
    sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(bind_proto))
    try:
        sock.bind((name, 0))
    except Exception:
        sock.close()
        raise
    return sock


def _setns(fd):
    if not hasattr(os, "setns"):
        raise OSError("os.setns is unavailable on this Python/Linux runtime")
    os.setns(fd, 0)


def _open_afpacket_socket(iface, bind_proto=ETH_P_ALL, netns=""):
    ns_name = _safe_netns(netns)
    if not ns_name:
        return _open_socket_bound(iface, bind_proto=bind_proto)

    ns_path = _netns_path(ns_name)
    if not os.path.exists(ns_path):
        raise OSError("FlowBus namespace does not exist: %s" % ns_name)

    original_fd = os.open("/proc/self/ns/net", os.O_RDONLY)
    target_fd = os.open(ns_path, os.O_RDONLY)
    try:
        _setns(target_fd)
        sock = _open_socket_bound(iface, bind_proto=bind_proto)
    finally:
        try:
            _setns(original_fd)
        finally:
            os.close(target_fd)
            os.close(original_fd)
    return sock


def _tx_endpoint_for_direction(engine, direction):
    if engine.get("tx_mode") == "netns-endpoint":
        if direction == "to_client":
            return engine.get("server_ns_iface"), engine.get("server_ns")
        return engine.get("client_ns_iface"), engine.get("client_ns")
    if direction == "to_client":
        return engine.get("server_iface"), ""
    return engine.get("client_iface"), ""


def _egress_endpoint_for_direction(engine, direction):
    if engine.get("tx_mode") == "netns-endpoint":
        if direction == "to_client":
            return engine.get("client_ns_iface"), engine.get("client_ns")
        return engine.get("server_ns_iface"), engine.get("server_ns")
    if direction == "to_client":
        return engine.get("client_iface"), ""
    return engine.get("server_iface"), ""


def egress_endpoint_for_method(engine, method):
    if str(method or "").upper() == "RESPMOD":
        return _egress_endpoint_for_direction(engine, "to_client")
    return _egress_endpoint_for_direction(engine, "to_server")


def _socket_key(iface, netns):
    return "%s:%s" % (_safe_netns(netns), _safe_iface(iface))


def _engine_socket(engine, iface, netns=""):
    name = _safe_iface(iface)
    if not name:
        raise OSError("empty FlowBus interface name")
    key = _socket_key(name, netns)
    with engine["lock"]:
        sockets = engine.setdefault("tx_sockets", {})
        sock = sockets.get(key)
        if sock is not None:
            return sock
        sock = _open_afpacket_socket(name, netns=netns)
        sockets[key] = sock
        return sock


def emit_flow(engine, flow_record, inter_packet_sleep_s=0.0):
    emitted = 0
    errors = []
    packets = flow_record.get("packets", ())
    for packet in packets:
        direction = packet.get("direction", "to_server")
        iface, netns = _tx_endpoint_for_direction(engine, direction)
        try:
            sock = _engine_socket(engine, iface, netns=netns)
            sock.send(packet.get("packet", b""))
            emitted += 1
            if inter_packet_sleep_s > 0.0:
                time.sleep(inter_packet_sleep_s)
        except OSError as exc:
            label = "%s/%s" % (_safe_netns(netns) or "host", iface)
            errors.append("%s:%s" % (label, exc))
            break
    if errors:
        raise OSError("FlowBus live emit failed after %d packets: %s" % (emitted, "; ".join(errors)))
    return emitted


def _probe_loop(sock, markers, deadline_monotonic, state):
    try:
        while time.monotonic() < deadline_monotonic and not state.get("stop", False):
            remaining = max(0.0, deadline_monotonic - time.monotonic())
            readable, _writable, _errors = select.select([sock], [], [], min(remaining, 0.05))
            if not readable:
                continue
            try:
                frame = sock.recv(65535)
            except OSError as exc:
                state["error"] = str(exc)
                return
            if any(marker in frame for marker in markers):
                state["seen"] = True
                state["seen_monotonic"] = time.monotonic()
                state["event"].set()
                return
    finally:
        try:
            sock.close()
        except OSError:
            pass


def start_egress_probe(iface, request_id, deadline_monotonic, netns=""):
    markers = packet_markers(request_id)
    state = {
        "iface": _safe_iface(iface),
        "netns": _safe_netns(netns),
        "markers": markers,
        "seen": False,
        "seen_monotonic": 0.0,
        "error": "",
        "stop": False,
        "event": threading.Event(),
    }
    sock = _open_afpacket_socket(state["iface"], netns=state["netns"])
    thread = threading.Thread(target=_probe_loop, args=(sock, markers, deadline_monotonic, state), daemon=True)
    state["thread"] = thread
    thread.start()
    return state


def stop_egress_probe(state):
    if not state:
        return
    state["stop"] = True
    event = state.get("event")
    if event is not None:
        event.set()
    thread = state.get("thread")
    if thread is not None:
        thread.join(timeout=0.5)


def wait_egress_probe(state, deadline_monotonic):
    if not state:
        return False
    remaining = max(0.0, deadline_monotonic - time.monotonic())
    event = state.get("event")
    if event is not None and remaining > 0.0:
        event.wait(timeout=remaining)
    return bool(state.get("seen", False))
