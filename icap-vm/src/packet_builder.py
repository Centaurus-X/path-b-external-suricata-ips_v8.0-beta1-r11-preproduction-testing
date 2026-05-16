#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Path-B v8.0 packet builder.

Builds synthetic Ethernet/IPv4/TCP packets for the FlowBus. The module does
not create capture files and does not use Suricata command-queue submission. Runtime
data is represented by dictionaries and bytes; no project-specific classes are
used.
"""
import os
import socket
import struct

ETHER_TYPE_IPV4 = 0x0800
PROTO_TCP = 6

TCP_FIN = 0x01
TCP_SYN = 0x02
TCP_RST = 0x04
TCP_PSH = 0x08
TCP_ACK = 0x10

DEFAULT_TCP_MSS = 1400
MAX_IPV4_TOTAL_LENGTH = 65535
IPV4_HEADER_LENGTH = 20
TCP_HEADER_LENGTH = 20
MAX_TCP_PAYLOAD_BY_IPV4 = MAX_IPV4_TOTAL_LENGTH - IPV4_HEADER_LENGTH - TCP_HEADER_LENGTH

DEFAULT_CLIENT_MAC = b"\x02\x8b\x00\x00\x00\x0a"
DEFAULT_SERVER_MAC = b"\x02\x8b\x00\x00\x00\x14"


def _env_int(name, default):
    try:
        return int(os.environ.get(name, str(default)))
    except (TypeError, ValueError):
        return default


def tcp_mss():
    value = _env_int("FLOWBUS_TCP_MSS", DEFAULT_TCP_MSS)
    if value < 256:
        return DEFAULT_TCP_MSS
    if value > MAX_TCP_PAYLOAD_BY_IPV4:
        return DEFAULT_TCP_MSS
    return value


def _safe_bytes(value):
    if value is None:
        return b""
    if isinstance(value, bytes):
        return value
    return str(value).encode("utf-8", errors="replace")


def _ones_complement_sum(data):
    payload = _safe_bytes(data)
    if len(payload) % 2 == 1:
        payload = payload + b"\x00"
    total = 0
    for idx in range(0, len(payload), 2):
        total += (payload[idx] << 8) + payload[idx + 1]
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def _ipv4_checksum(header):
    return _ones_complement_sum(header)


def _tcp_checksum(saddr_b, daddr_b, tcp_segment):
    segment_len = len(tcp_segment)
    if segment_len > MAX_IPV4_TOTAL_LENGTH:
        raise ValueError("tcp segment too large for IPv4 pseudo-header: %d" % segment_len)
    pseudo = (
        saddr_b
        + daddr_b
        + b"\x00"
        + struct.pack(">B", PROTO_TCP)
        + struct.pack(">H", segment_len)
    )
    return _ones_complement_sum(pseudo + tcp_segment)


def build_ethernet(src_mac=DEFAULT_CLIENT_MAC, dst_mac=DEFAULT_SERVER_MAC):
    return dst_mac + src_mac + struct.pack(">H", ETHER_TYPE_IPV4)


def build_ipv4(saddr_str, daddr_str, payload_len, ip_id=0x1234, ttl=64):
    saddr_b = socket.inet_aton(saddr_str)
    daddr_b = socket.inet_aton(daddr_str)
    total_len = IPV4_HEADER_LENGTH + payload_len
    if total_len > MAX_IPV4_TOTAL_LENGTH:
        raise ValueError("ipv4 packet too large: %d" % total_len)

    header_partial = struct.pack(
        ">BBHHHBBH4s4s",
        0x45,
        0x00,
        total_len,
        ip_id & 0xFFFF,
        0x4000,
        ttl,
        PROTO_TCP,
        0,
        saddr_b,
        daddr_b,
    )
    checksum = _ipv4_checksum(header_partial)
    header = struct.pack(
        ">BBHHHBBH4s4s",
        0x45,
        0x00,
        total_len,
        ip_id & 0xFFFF,
        0x4000,
        ttl,
        PROTO_TCP,
        checksum,
        saddr_b,
        daddr_b,
    )
    return header, saddr_b, daddr_b


def build_tcp(saddr_b, daddr_b, sport, dport, seq, ack, flags, payload=b"", window=0xFFFF):
    data = _safe_bytes(payload)
    if len(data) > MAX_TCP_PAYLOAD_BY_IPV4:
        raise ValueError("tcp payload too large: %d" % len(data))
    data_offset_byte = 0x50
    seq_value = int(seq) & 0xFFFFFFFF
    ack_value = int(ack) & 0xFFFFFFFF
    header_partial = struct.pack(
        ">HHIIBBHHH",
        int(sport),
        int(dport),
        seq_value,
        ack_value,
        data_offset_byte,
        int(flags),
        int(window),
        0,
        0,
    )
    checksum = _tcp_checksum(saddr_b, daddr_b, header_partial + data)
    header = struct.pack(
        ">HHIIBBHHH",
        int(sport),
        int(dport),
        seq_value,
        ack_value,
        data_offset_byte,
        int(flags),
        int(window),
        checksum,
        0,
    )
    return header + data


def _mac_pair(direction):
    if direction == "to_client":
        return DEFAULT_SERVER_MAC, DEFAULT_CLIENT_MAC
    return DEFAULT_CLIENT_MAC, DEFAULT_SERVER_MAC


def build_packet(saddr_str, daddr_str, sport, dport, seq, ack, flags, payload=b"", direction="to_server"):
    data = _safe_bytes(payload)
    tcp = build_tcp(
        socket.inet_aton(saddr_str),
        socket.inet_aton(daddr_str),
        sport,
        dport,
        seq,
        ack,
        flags,
        data,
    )
    ip_header, _saddr_b, _daddr_b = build_ipv4(
        saddr_str,
        daddr_str,
        payload_len=len(tcp),
    )
    src_mac, dst_mac = _mac_pair(direction)
    return build_ethernet(src_mac=src_mac, dst_mac=dst_mac) + ip_header + tcp


def iter_chunks(data, chunk_size):
    payload = _safe_bytes(data)
    pos = 0
    size = len(payload)
    safe_size = max(1, int(chunk_size))
    while pos < size:
        end = min(size, pos + safe_size)
        yield payload[pos:end]
        pos = end
