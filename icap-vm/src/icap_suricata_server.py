#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Path-B v8.0: ICAP server with FlowBus Analysis-Orchestrator.

Data flow:
  Squid SSL-Bump/Reverse-Proxy -> ICAP REQMOD/RESPMOD -> HTTP-cleartext
  -> FlowBus synthetic TCP/HTTP packets -> Suricata AF_PACKET IPS lane
  -> Suricata native drop/alert evidence via EVE and FlowBus egress proof
  -> deterministic ICAP allow/block verdict.

The historical file-queue inspection path has been removed from v8.
"""
import functools
import ipaddress
import json
import logging
import os
import socket
import sys
import threading
import time
import traceback
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eve_correlator
import eve_event_index
import flowbus_engine_pool
import flowbus_orchestrator
import icap_parser

ISTAG = "PROXYLAB-PATHB-ICAP-SURICATA-V8.0"
TEXT_RESPONSE_MARKERS = (
    "text/",
    "application/json",
    "application/javascript",
    "application/x-javascript",
    "application/ecmascript",
    "application/xml",
    "application/xhtml+xml",
    "application/rss+xml",
    "application/atom+xml",
    "image/svg+xml",
)
SKIP_ENCODINGS = ("gzip", "br", "zstd", "deflate")
DEFAULT_STATIC_BYPASS_EXTENSIONS = (
    ".css", ".js", ".mjs", ".map",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".avif", ".bmp",
    ".woff", ".woff2", ".ttf", ".otf", ".eot",
    ".mp4", ".webm", ".mp3", ".m4a", ".m4v", ".ogg", ".wav",
    ".wasm", ".json",
)
SUSPICIOUS_REQMOD_UA_SUBSTRINGS = ("XMRig/",)
COBALTSTRIKE_UA_NEEDLES = ("MSIE 10.0", "Windows NT 6.1")
DEFENSIVE_REQMOD_URI_NEEDLES = ("/cm/", "/admin/get.php")
def _env_int(name, default):
    try:
        return int(os.environ.get(name, str(default)))
    except (TypeError, ValueError):
        return default


def _env_float(name, default):
    try:
        return float(os.environ.get(name, str(default)))
    except (TypeError, ValueError):
        return default


def _env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _is_auto_text(value):
    return value is None or value.strip().lower() in ("", "auto", "detect")


def _env_address(name, default, fallback_name="PATHB_SURICATA_IP"):
    raw = os.environ.get(name)
    if not _is_auto_text(raw):
        return raw.strip()
    fallback = os.environ.get(fallback_name)
    if not _is_auto_text(fallback):
        return fallback.strip()
    return default


def _env_csv(name):
    raw = os.environ.get(name, "")
    return [item.strip() for item in raw.split(",") if item.strip()]


def _env_allowed_clients():
    raw = os.environ.get("ALLOWED_CLIENTS", "")
    if not _is_auto_text(raw):
        return [item.strip() for item in raw.split(",") if item.strip()]
    values = ["127.0.0.1"]
    for name in ("PATHB_PROXY_IP", "PATHB_SURICATA_IP", "ICAP_BIND"):
        value = os.environ.get(name)
        if not _is_auto_text(value) and value not in values:
            values.append(value.strip())
    return values


def _env_text_markers():
    raw = os.environ.get("RESPMOD_TEXT_CONTENT_TYPES", "")
    if not raw.strip():
        return TEXT_RESPONSE_MARKERS
    values = []
    for item in raw.split(","):
        value = item.strip().lower()
        if value:
            values.append(value)
    return tuple(values) if values else TEXT_RESPONSE_MARKERS


CFG = {
    "bind": _env_address("ICAP_BIND", "0.0.0.0"),
    "port": _env_int("ICAP_PORT", 1345),
    "health_bind": _env_address("HEALTH_BIND", _env_address("ICAP_BIND", "0.0.0.0")),
    "health_port": _env_int("HEALTH_PORT", 2345),
    "workers": _env_int("ICAP_WORKERS", 8),
    "max_request_bytes": _env_int("MAX_REQUEST_BYTES", 32 * 1024 * 1024),
    "socket_timeout_s": _env_float("SOCKET_TIMEOUT_S", 2.0),
    "icap_read_timeout_s": _env_float("ICAP_READ_TIMEOUT_S", 0.8),
    "wait_timeout_ms": _env_int("WAIT_TIMEOUT_MS", 500),
    "reqmod_wait_timeout_ms": _env_int("REQMOD_WAIT_TIMEOUT_MS", _env_int("WAIT_TIMEOUT_MS", 500)),
    "respmod_wait_timeout_ms": _env_int("RESPMOD_WAIT_TIMEOUT_MS", 400),
    "analysis_backend": os.environ.get("ANALYSIS_BACKEND", "flowbus-sim").strip().lower(),
    "eve_path": os.environ.get("EVE_PATH", "/var/log/suricata-icap/eve.json"),
    "eve_event_index_enabled": _env_bool("EVE_EVENT_INDEX_ENABLED", True),
    "eve_event_poll_s": _env_float("EVE_EVENT_POLL_S", 0.02),
    "eve_event_index_max_events": _env_int("EVE_EVENT_INDEX_MAX_EVENTS", 8192),
    "flowbus_client_iface": os.environ.get("FLOWBUS_CLIENT_IFACE", "pbfb_suri_a"),
    "flowbus_server_iface": os.environ.get("FLOWBUS_SERVER_IFACE", "pbfb_suri_b"),
    "flowbus_engine_concurrency": _env_int("FLOWBUS_ENGINE_CONCURRENCY", _env_int("ICAP_WORKERS", 8)),
    "flowbus_inter_packet_sleep_us": _env_float("FLOWBUS_INTER_PACKET_SLEEP_US", 0.0),
    "flowbus_egress_probe": _env_bool("FLOWBUS_EGRESS_PROBE", True),
    "flowbus_egress_grace_ms": _env_float("FLOWBUS_EGRESS_GRACE_MS", 150.0),
    "flowbus_no_egress_policy": os.environ.get("FLOWBUS_NO_EGRESS_POLICY", "allow").strip().lower(),
    "flowbus_egress_accept_methods": _env_csv("FLOWBUS_EGRESS_ACCEPT_METHODS") or ["REQMOD"],
    "flowbus_client_ns": os.environ.get("FLOWBUS_CLIENT_NS", "pbfb-client"),
    "flowbus_server_ns": os.environ.get("FLOWBUS_SERVER_NS", "pbfb-server"),
    "flowbus_client_ns_iface": os.environ.get("FLOWBUS_CLIENT_NS_IFACE", "pbfb_a0"),
    "flowbus_server_ns_iface": os.environ.get("FLOWBUS_SERVER_NS_IFACE", "pbfb_b0"),
    "flowbus_tx_mode": os.environ.get("FLOWBUS_TX_MODE", "netns-endpoint"),
    "flowbus_simulation_fallback": _env_bool("FLOWBUS_SIMULATION_FALLBACK", False),
    "suricata_engine_pool": os.environ.get("SURICATA_ENGINE_POOL", ""),
    "suricata_engine_scheduler": os.environ.get("SURICATA_ENGINE_SCHEDULER", "least-inflight"),
    "fail_closed": _env_bool("FAIL_CLOSED", False),
    "block_on_any_alert": _env_bool("BLOCK_ON_ANY_ALERT", False),
    "block_sid_ranges": eve_correlator.parse_sid_ranges(os.environ.get("BLOCK_SID_RANGES", "9100500-9100999")),
    "allowed_clients": _env_allowed_clients(),
    "log_path": os.environ.get("LOG_PATH", "/var/log/icap-suricata/server.log"),
    "preview_enabled": _env_bool("ICAP_PREVIEW_ENABLE", True),
    "preview_size": _env_int("ICAP_PREVIEW_SIZE", 32768),
    "respmod_enabled": _env_bool("RESPMOD_ENABLED", True),
    "respmod_preview_scan": _env_bool("RESPMOD_PREVIEW_SCAN", True),
    "respmod_scan_all_content_types": _env_bool("RESPMOD_SCAN_ALL_CONTENT_TYPES", True),
    "respmod_skip_compressed": _env_bool("RESPMOD_SKIP_COMPRESSED", False),
    "respmod_max_scan_bytes": _env_int("RESPMOD_MAX_SCAN_BYTES", 1048576),
    "respmod_scan_small_bodies_bytes": _env_int("RESPMOD_SCAN_SMALL_BODIES_BYTES", 1048576),
    "respmod_force_scan_markers": _env_csv("RESPMOD_FORCE_SCAN_MARKERS"),
    "respmod_text_markers": _env_text_markers(),
    "reqmod_static_bypass_enabled": _env_bool("REQMOD_STATIC_BYPASS_ENABLED", False),
    "reqmod_static_bypass_extensions": _env_csv("REQMOD_STATIC_BYPASS_EXTENSIONS"),
    "reqmod_static_bypass_log_sample_rate": _env_int("REQMOD_STATIC_BYPASS_LOG_SAMPLE_RATE", 0),
    "latency_sample_every": _env_int("LATENCY_SAMPLE_EVERY", 0),
    "slow_request_log_ms": _env_float("SLOW_REQUEST_LOG_MS", 0.0),
    "log_monitor_alerts": _env_bool("LOG_MONITOR_ALERTS", False),
    "log_client_aborts": _env_bool("LOG_CLIENT_ABORTS", False),
    "log_incomplete_reads": _env_bool("LOG_INCOMPLETE_READS", False),
}

_SOURCE_PORT_COUNTER = [41000]
_PORT_LOCK = threading.Lock()
_WORKER_SEMAPHORE = threading.BoundedSemaphore(max(1, CFG["workers"]))
_FLOWBUS_POOL = flowbus_engine_pool.build_pool(CFG)
_EVE_INDEX = eve_event_index.build_index(
    flowbus_engine_pool.eve_paths(_FLOWBUS_POOL),
    poll_s=CFG["eve_event_poll_s"],
    max_events=CFG["eve_event_index_max_events"],
) if CFG["eve_event_index_enabled"] else None
_STATS = {
    "requests_total": 0,
    "requests_reqmod_total": 0,
    "requests_respmod_total": 0,
    "requests_blocked_total": 0,
    "requests_allowed_204_total": 0,
    "alerts_total": 0,
    "fail_open_total": 0,
    "fail_closed_total": 0,
    "errors_total": 0,
    "client_aborts_total": 0,
    "read_timeouts_total": 0,
    "incomplete_messages_total": 0,
    "bytes_in_total": 0,
    "respmod_skipped_total": 0,
    "respmod_preview_total": 0,
    "respmod_scanned_total": 0,
    "respmod_force_scan_total": 0,
    "respmod_small_body_scan_total": 0,
    "preview_early_ready_total": 0,
    "reqmod_bypassed_total": 0,
    "reqmod_bypassed_static_total": 0,
    "reqmod_bypassed_safe_get_total": 0,
    "latency_samples_total": 0,
    "handle_total_ms_total": 0.0,
    "inspect_total_ms_total": 0.0,
    "inspect_reqmod_ms_total": 0.0,
    "inspect_respmod_ms_total": 0.0,
    "flowbus_engine_acquire_ms_total": 0.0,
    "flowbus_build_ms_total": 0.0,
    "flowbus_emit_ms_total": 0.0,
    "flowbus_eve_wait_ms_total": 0.0,
    "flowbus_egress_wait_ms_total": 0.0,
    "flowbus_total_ms_total": 0.0,
    "flowbus_inspect_total": 0,
    "flowbus_live_total": 0,
    "flowbus_sim_total": 0,
    "flowbus_sim_fallback_total": 0,
    "flowbus_egress_seen_total": 0,
    "flowbus_egress_timeout_total": 0,
    "flowbus_no_egress_block_total": 0,
    "flowbus_no_egress_allow_total": 0,
}
_STATS_LOCK = threading.Lock()
_LATENCY_SAMPLE_COUNTER = [0]
_LATENCY_SAMPLE_LOCK = threading.Lock()


def _latency_should_sample():
    every = CFG.get("latency_sample_every", 0)
    if every <= 0:
        return False
    with _LATENCY_SAMPLE_LOCK:
        _LATENCY_SAMPLE_COUNTER[0] += 1
        return _LATENCY_SAMPLE_COUNTER[0] % every == 0


def _ms_since(start):
    return (time.monotonic() - start) * 1000.0


def _latency_log(request_id, method, stages_ms):
    _bump("latency_samples_total")
    parts = ", ".join("%s=%.1fms" % (name, value) for name, value in stages_ms)
    logging.info("LATENCY rid=%s method=%s %s", request_id, method, parts)


def _bump(key, n=1):
    with _STATS_LOCK:
        _STATS[key] = _STATS.get(key, 0) + n


def _next_src_port():
    with _PORT_LOCK:
        value = _SOURCE_PORT_COUNTER[0]
        _SOURCE_PORT_COUNTER[0] += 1
        if _SOURCE_PORT_COUNTER[0] > 60999:
            _SOURCE_PORT_COUNTER[0] = 41000
        return value


def setup_logging():
    handlers = []
    fmt = "%(asctime)s [%(levelname)s] %(message)s"
    try:
        os.makedirs(os.path.dirname(CFG["log_path"]), exist_ok=True)
        handlers.append(logging.FileHandler(CFG["log_path"]))
    except OSError:
        pass
    handlers.append(logging.StreamHandler(sys.stderr))
    logging.basicConfig(level=logging.INFO, format=fmt, handlers=handlers)


def _safe_ipv4(value, default="10.255.0.10"):
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return default
    if ip.version != 4:
        return default
    return str(ip)


def _client_is_allowed(addr):
    if not CFG["allowed_clients"]:
        return True
    client_ip = addr[0]
    for item in CFG["allowed_clients"]:
        try:
            if "/" in item:
                if ipaddress.ip_address(client_ip) in ipaddress.ip_network(item, strict=False):
                    return True
            elif client_ip == item:
                return True
        except ValueError:
            continue
    return False


def _split_http_hdr_body(http_bytes):
    idx = http_bytes.find(b"\r\n\r\n")
    if idx < 0:
        return len(http_bytes)
    return idx + 4


def _http_headers(http_bytes):
    line_end = http_bytes.find(b"\r\n")
    if line_end < 0:
        return {}
    hdr_end = http_bytes.find(b"\r\n\r\n")
    if hdr_end < 0:
        hdr_end = len(http_bytes)
    return icap_parser.parse_headers(http_bytes[line_end + 2:hdr_end])


def _http_body_len(http_bytes):
    return max(0, len(http_bytes) - _split_http_hdr_body(http_bytes))


def _content_type_is_text(headers):
    content_type = headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if not content_type:
        return False
    for marker in CFG["respmod_text_markers"]:
        if marker.endswith("/"):
            if content_type.startswith(marker):
                return True
        elif content_type == marker or marker in content_type:
            return True
    return False


def _content_type_is_download_or_unknown(headers):
    content_type = headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if not content_type:
        return True
    if content_type in (
        "application/octet-stream",
        "binary/octet-stream",
        "application/x-msdownload",
        "application/x-dosexec",
        "application/download",
        "application/x-download",
    ):
        return True
    if "executable" in content_type or "download" in content_type:
        return True
    return False


def _content_is_compressed(headers):
    encoding = headers.get("content-encoding", "").strip().lower()
    if not encoding or encoding == "identity":
        return False
    for marker in SKIP_ENCODINGS:
        if marker in encoding:
            return True
    return True


def _force_scan_marker_present(response_bytes):
    markers = CFG["respmod_force_scan_markers"]
    if not markers:
        return False
    for marker in markers:
        if marker and marker.encode("utf-8", errors="ignore") in response_bytes:
            return True
    return False


def _response_should_scan(response_bytes, is_preview, preview_has_ieof):
    if not CFG["respmod_enabled"]:
        return False, "respmod-disabled"
    if not response_bytes:
        return False, "empty-response"

    headers = _http_headers(response_bytes)
    body_len = _http_body_len(response_bytes)
    if body_len <= 0:
        return False, "response-without-body"

    if _force_scan_marker_present(response_bytes):
        _bump("respmod_force_scan_total")
        return True, "force-marker-scan"

    small_body_limit = CFG["respmod_scan_small_bodies_bytes"]
    is_small_body = small_body_limit > 0 and body_len <= small_body_limit

    if is_preview and not preview_has_ieof:
        if not CFG["respmod_preview_scan"]:
            return False, "preview-fast-allow"
        if CFG["respmod_skip_compressed"] and _content_is_compressed(headers):
            return False, "preview-compressed-skip"
        if CFG["respmod_scan_all_content_types"] or _content_type_is_text(headers):
            return True, "preview-text-scan"
        if is_small_body and _content_type_is_download_or_unknown(headers):
            _bump("respmod_small_body_scan_total")
            return True, "preview-small-download-scan"
        return False, "preview-nontext-skip"

    max_scan_bytes = CFG["respmod_max_scan_bytes"]
    if max_scan_bytes > 0 and body_len > max_scan_bytes:
        return False, "body-too-large"
    if CFG["respmod_skip_compressed"] and _content_is_compressed(headers):
        return False, "compressed-skip"
    if CFG["respmod_scan_all_content_types"] or _content_type_is_text(headers):
        return True, "text-scan"
    if is_small_body and _content_type_is_download_or_unknown(headers):
        _bump("respmod_small_body_scan_total")
        return True, "small-download-scan"
    return False, "nontext-skip"



def _to_chunked(body_bytes):
    if not body_bytes:
        return b"0\r\n\r\n"
    out = bytearray()
    chunk_size = 16384
    pos = 0
    size = len(body_bytes)
    while pos < size:
        end = min(size, pos + chunk_size)
        chunk = body_bytes[pos:end]
        out.extend(("%x\r\n" % len(chunk)).encode("ascii"))
        out.extend(chunk)
        out.extend(b"\r\n")
        pos = end
    out.extend(b"0\r\n\r\n")
    return bytes(out)


def _icap_reason(value, default):
    text = str(value or default).replace("\r", " ").replace("\n", " ").strip()
    return text if text else default


def icap_204(reason="No Content"):
    response = (
        "ICAP/1.0 204 %s\r\n"
        "ISTag: \"%s\"\r\n"
        "Server: proxylab-pathb-icap-suricata\r\n"
        "Connection: close\r\n\r\n" % (_icap_reason(reason, "No Content"), ISTAG)
    ).encode("ascii", errors="replace")
    _bump("requests_allowed_204_total")
    return response


def icap_500(reason="Internal Server Error"):
    return (
        "ICAP/1.0 500 %s\r\n"
        "ISTag: \"%s\"\r\n"
        "Server: proxylab-pathb-icap-suricata\r\n"
        "Connection: close\r\n\r\n" % (_icap_reason(reason, "Internal Server Error"), ISTAG)
    ).encode("ascii", errors="replace")


def icap_options_response():
    preview_block = ""
    if CFG["preview_enabled"] and CFG["preview_size"] > 0:
        preview_block = "Preview: %d\r\nTransfer-Preview: *\r\n" % CFG["preview_size"]
    response = (
        "ICAP/1.0 200 OK\r\n"
        "ISTag: \"%s\"\r\n"
        "Server: proxylab-pathb-icap-suricata\r\n"
        "Methods: REQMOD, RESPMOD\r\n"
        "Service: Proxylab Path-B Suricata FlowBus ICAP IPS\r\n"
        "Max-Connections: %d\r\n"
        "Options-TTL: 60\r\n"
        "Allow: 204\r\n"
        "%s"
        "X-Include: X-Client-IP, X-Server-IP, X-Authenticated-User\r\n"
        "Encapsulated: null-body=0\r\n"
        "Connection: close\r\n\r\n"
    ) % (ISTAG, CFG["workers"], preview_block)
    return response.encode("ascii")


def build_block_html(signature, severity, request_id):
    safe_sig = str(signature).replace("<", "&lt;").replace(">", "&gt;")
    safe_sev = str(severity).replace("<", "&lt;").replace(">", "&gt;")
    safe_rid = str(request_id).replace("<", "&lt;").replace(">", "&gt;")
    html = (
        "<!doctype html>\r\n"
        "<html><head><meta charset='utf-8'>"
        "<title>Blocked by Proxylab Path-B</title>"
        "<style>body{font-family:sans-serif;max-width:760px;margin:48px auto;"
        "padding:24px;background:#fafafa;color:#222}h1{color:#a40000}"
        "code{background:#eee;padding:2px 5px}</style></head>"
        "<body><h1>Access blocked</h1>"
        "<p>This HTTP transaction was blocked by the external "
        "<strong>ICAP server with Suricata FlowBus backend</strong>.</p>"
        "<p>Signature: <code>%s</code><br>Severity: <code>%s</code><br>"
        "Request-ID: <code>%s</code></p>"
        "<p>Please report this request ID to IT if this access is business-required.</p>"
        "</body></html>\r\n" % (safe_sig, safe_sev, safe_rid)
    )
    return html.encode("utf-8")


def make_block_response(signature, severity, request_id):
    body = build_block_html(signature, severity, request_id)
    headers = (
        "HTTP/1.1 403 Forbidden\r\n"
        "Content-Type: text/html; charset=utf-8\r\n"
        "Content-Length: %d\r\n"
        "X-Blocked-By: Proxylab-PathB-ICAP-Suricata-FlowBus\r\n"
        "X-ICAP-Request-ID: %s\r\n"
        "Connection: close\r\n\r\n" % (len(body), request_id)
    ).encode("ascii")
    return headers + body


def icap_200_with_http_response(http_response_bytes):
    body_offset = _split_http_hdr_body(http_response_bytes)
    head = (
        "ICAP/1.0 200 OK\r\n"
        "ISTag: \"%s\"\r\n"
        "Server: proxylab-pathb-icap-suricata\r\n"
        "Connection: close\r\n"
        "Encapsulated: res-hdr=0, res-body=%d\r\n\r\n" % (ISTAG, body_offset)
    ).encode("ascii")
    return head + http_response_bytes[:body_offset] + _to_chunked(http_response_bytes[body_offset:])


def _event_should_block(event):
    alert = event.get("alert", {}) if isinstance(event, dict) else {}
    action = str(alert.get("action", "")).lower()
    verdict = event.get("verdict", {}) if isinstance(event, dict) else {}
    verdict_action = str(verdict.get("action", "")).lower()
    if action == "blocked" or verdict_action in ("drop", "reject"):
        return True
    if eve_correlator.alert_is_in_sid_ranges(event, CFG["block_sid_ranges"]):
        return True
    return CFG["block_on_any_alert"]


def _reqmod_extract_request_summary(request_bytes):
    if not request_bytes:
        return None
    request_line = icap_parser.parse_http_request_line(request_bytes)
    if request_line is None:
        return None
    method_token, uri_token, _version = request_line
    method_upper = str(method_token).upper()
    head, _sep, _body = request_bytes.partition(b"\r\n\r\n")
    if b"\r\n" in head:
        header_block = head.split(b"\r\n", 1)[1]
    else:
        header_block = b""
    headers = icap_parser.parse_headers(header_block)
    return {"method": method_upper, "uri": uri_token, "headers": headers}


def _reqmod_uri_path_lower(uri_token):
    if not uri_token:
        return ""
    uri_text = str(uri_token)
    without_fragment = uri_text.split("#", 1)[0]
    without_query = without_fragment.split("?", 1)[0]
    return without_query.lower()


def _reqmod_user_agent_is_safe(user_agent):
    if not user_agent:
        return False
    ua_text = str(user_agent)
    for needle in SUSPICIOUS_REQMOD_UA_SUBSTRINGS:
        if needle in ua_text:
            return False
    if all(needle in ua_text for needle in COBALTSTRIKE_UA_NEEDLES):
        return False
    return True


def _reqmod_headers_have_proxylab_marker(headers):
    for key in headers.keys():
        if str(key).lower().startswith("x-proxylab-"):
            return True
    return False


def _resolve_static_bypass_extensions():
    raw = CFG.get("reqmod_static_bypass_extensions") or ()
    if not raw:
        return DEFAULT_STATIC_BYPASS_EXTENSIONS
    cleaned = []
    for item in raw:
        value = str(item).strip().lower()
        if not value:
            continue
        if not value.startswith("."):
            value = "." + value
        cleaned.append(value)
    return tuple(cleaned) if cleaned else DEFAULT_STATIC_BYPASS_EXTENSIONS


_STATIC_BYPASS_EXTENSIONS_CACHE = _resolve_static_bypass_extensions()


def _reqmod_should_bypass(request_bytes):
    if not CFG["reqmod_static_bypass_enabled"]:
        return False, ""
    summary = _reqmod_extract_request_summary(request_bytes)
    if summary is None:
        return False, ""
    if summary["method"] != "GET":
        return False, ""
    path_lower = _reqmod_uri_path_lower(summary["uri"])
    if not path_lower:
        return False, ""
    for needle in DEFENSIVE_REQMOD_URI_NEEDLES:
        if needle in path_lower:
            return False, ""
    if not path_lower.endswith(_STATIC_BYPASS_EXTENSIONS_CACHE):
        return False, ""
    headers = summary["headers"]
    if _reqmod_headers_have_proxylab_marker(headers):
        return False, ""
    try:
        content_length_value = int(str(headers.get("content-length", "0")).strip())
    except (TypeError, ValueError):
        content_length_value = 0
    if content_length_value > 0:
        return False, ""
    if not _reqmod_user_agent_is_safe(headers.get("user-agent", "")):
        return False, ""
    return True, "static-asset-bypass"


def _reqmod_maybe_log_bypass(request_id, path_reason):
    sample_rate = CFG.get("reqmod_static_bypass_log_sample_rate", 0)
    if sample_rate <= 0:
        return
    with _STATS_LOCK:
        count = _STATS.get("reqmod_bypassed_total", 0)
    if count > 0 and count % sample_rate == 0:
        logging.info("REQMOD_BYPASS rid=%s reason=%s count=%s", request_id, path_reason, count)


def _safe_int_text(value, default):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def _chunked_available_payload_len(data, limit):
    pos = 0
    total = 0
    n = len(data)
    safe_limit = max(0, int(limit))
    while pos < n and total < safe_limit:
        eol = data.find(b"\r\n", pos)
        if eol < 0:
            break
        size_line = data[pos:eol].decode("ascii", errors="replace").strip()
        size_text = size_line.split(";", 1)[0].strip()
        try:
            size = int(size_text, 16)
        except ValueError:
            return min(n, safe_limit)
        pos = eol + 2
        if size == 0:
            return total
        available = max(0, n - pos)
        take = min(size, available)
        total += take
        if available < size:
            return total
        pos += size
        if data[pos:pos + 2] == b"\r\n":
            pos += 2
        else:
            return total
    return total


def _icap_preview_cutoff_reached(buf):
    if not CFG["preview_enabled"] or CFG["preview_size"] <= 0:
        return False
    parsed = icap_parser.parse_icap_message(buf)
    if parsed is None:
        return False
    method = parsed.get("method", "")
    if method not in ("REQMOD", "RESPMOD"):
        return False
    headers = parsed.get("headers", {})
    if "preview" not in headers:
        return False
    encap = parsed.get("encapsulated", {})
    body = parsed.get("body", b"")
    body_offsets = []
    for key in ("req-body", "res-body"):
        if key in encap:
            body_offsets.append(encap[key])
    if not body_offsets:
        return False
    body_offset = min(body_offsets)
    if len(body) < body_offset:
        return False
    requested_preview = _safe_int_text(headers.get("preview"), CFG["preview_size"])
    preview_limit = min(max(0, requested_preview), max(0, CFG["preview_size"]))
    if preview_limit <= 0:
        return True
    chunked = body[body_offset:]
    available = _chunked_available_payload_len(chunked, preview_limit)
    return available >= preview_limit


def _recv_full_message(conn):
    buf = bytearray()
    conn.settimeout(CFG["icap_read_timeout_s"])
    while len(buf) < CFG["max_request_bytes"]:
        try:
            chunk = conn.recv(8192)
        except socket.timeout:
            if not buf:
                raise TimeoutError("no ICAP bytes received before timeout")
            _bump("incomplete_messages_total")
            raise TimeoutError("incomplete ICAP message after %d bytes" % len(buf))
        if not chunk:
            break
        buf.extend(chunk)
        current = bytes(buf)
        if icap_parser.icap_message_is_complete(current):
            return current
        if _icap_preview_cutoff_reached(current):
            _bump("preview_early_ready_total")
            return current
    if len(buf) >= CFG["max_request_bytes"]:
        raise ValueError("ICAP message exceeds MAX_REQUEST_BYTES")
    return bytes(buf)


def _send_fail_policy(conn, request_id, reason):
    if CFG["fail_closed"]:
        conn.sendall(icap_200_with_http_response(make_block_response(reason, 3, request_id)))
        _bump("requests_blocked_total")
        _bump("fail_closed_total")
    else:
        conn.sendall(icap_204("fail-open"))
        _bump("fail_open_total")


def _extract_message_parts(method, body, encap):
    if method == "REQMOD":
        request_bytes = icap_parser.extract_http_request_from_encapsulated(body, encap)
        return request_bytes, b"", request_bytes
    if method == "RESPMOD":
        request_bytes = icap_parser.extract_http_request_from_encapsulated(body, encap)
        response_bytes = icap_parser.extract_http_response_from_encapsulated(body, encap)
        return request_bytes, response_bytes, response_bytes
    return b"", b"", b""


def _send_allow(conn, reason="No Content"):
    conn.sendall(icap_204(reason))


def _update_flowbus_stats(method, result):
    if not isinstance(result, dict):
        return
    backend = str(result.get("backend", ""))
    timings = result.get("timings_ms", {}) if isinstance(result.get("timings_ms"), dict) else {}
    _bump("flowbus_inspect_total")
    if "live" in backend:
        _bump("flowbus_live_total")
    elif "fallback" in backend:
        _bump("flowbus_sim_fallback_total")
    else:
        _bump("flowbus_sim_total")
    if result.get("egress_seen"):
        _bump("flowbus_egress_seen_total")
    elif CFG.get("flowbus_egress_probe"):
        _bump("flowbus_egress_timeout_total")
        reason_text = str(result.get("reason", ""))
        if reason_text.startswith("suricata-ips-no-egress-block"):
            _bump("flowbus_no_egress_block_total")
        elif reason_text.startswith("suricata-ips-no-egress-allow"):
            _bump("flowbus_no_egress_allow_total")
    _bump("flowbus_engine_acquire_ms_total", float(timings.get("engine_acquire_ms", 0.0) or 0.0))
    _bump("flowbus_build_ms_total", float(timings.get("flow_build_ms", timings.get("build_emit_ms", 0.0)) or 0.0))
    _bump("flowbus_emit_ms_total", float(timings.get("flow_emit_ms", 0.0) or 0.0))
    _bump("flowbus_eve_wait_ms_total", float(timings.get("eve_wait_ms", 0.0) or 0.0))
    _bump("flowbus_egress_wait_ms_total", float(timings.get("egress_wait_ms", 0.0) or 0.0))
    _bump("flowbus_total_ms_total", float(timings.get("total_ms", 0.0) or 0.0))
    _bump("inspect_total_ms_total", float(timings.get("total_ms", 0.0) or 0.0))
    if method == "REQMOD":
        _bump("inspect_reqmod_ms_total", float(timings.get("total_ms", 0.0) or 0.0))
    elif method == "RESPMOD":
        _bump("inspect_respmod_ms_total", float(timings.get("total_ms", 0.0) or 0.0))


def _handle_scan_result(conn, request_id, method, client_ip, result):
    _update_flowbus_stats(method, result)
    if not isinstance(result, dict):
        _send_fail_policy(conn, request_id, "FlowBus backend returned invalid result")
        return

    status = str(result.get("status", "allow")).lower()
    if status in ("fail-open", "fail-closed"):
        _send_fail_policy(conn, request_id, result.get("reason", "FlowBus backend unavailable"))
        return

    event = result.get("event")
    if event is not None:
        _bump("alerts_total")
    if status == "block":
        alert = event.get("alert", {}) if isinstance(event, dict) else {}
        signature = alert.get("signature", "suricata alert")
        severity = alert.get("severity", 1)
        response = make_block_response(signature, severity, request_id)
        conn.sendall(icap_200_with_http_response(response))
        _bump("requests_blocked_total")
        logging.info("BLOCK rid=%s method=%s client=%s backend=%s sig=%r", request_id, method, client_ip, result.get("backend"), signature)
        return

    reason = result.get("reason", "No Content")
    _send_allow(conn, reason)
    if event is not None:
        alert = event.get("alert", {}) if isinstance(event, dict) else {}
        signature = alert.get("signature", "suricata alert")
        if CFG["log_monitor_alerts"]:
            logging.info("ALERT rid=%s method=%s client=%s backend=%s sig=%r", request_id, method, client_ip, result.get("backend"), signature)
        else:
            logging.debug("ALERT rid=%s method=%s client=%s backend=%s sig=%r", request_id, method, client_ip, result.get("backend"), signature)


def inspect_http(method, request_bytes, response_bytes, src_ip, dst_ip, src_port, dst_port, request_id=None):
    rid = request_id or "vf-%d-%d" % (int(time.time() * 1000000), int(src_port))
    pool_context = {"eve_index": _EVE_INDEX if CFG.get("eve_event_index_enabled") else None}
    return flowbus_orchestrator.inspect_http(
        CFG,
        _FLOWBUS_POOL,
        pool_context,
        _event_should_block,
        method,
        rid,
        request_bytes,
        response_bytes,
        src_ip,
        dst_ip,
        src_port,
        dst_port,
    )


def handle_connection(conn, addr):
    request_id = uuid.uuid4().hex[:12]
    handle_start = time.monotonic()
    sample_active = _latency_should_sample()
    latency_stages = []
    method = "REQMOD"
    acquired = _WORKER_SEMAPHORE.acquire(timeout=CFG["socket_timeout_s"])
    if not acquired:
        try:
            conn.sendall(icap_500("server busy"))
        except OSError:
            pass
        return
    try:
        if not _client_is_allowed(addr):
            logging.warning("reject unauthorized ICAP client %s", addr[0])
            conn.sendall(icap_500("unauthorized client"))
            return

        raw = _recv_full_message(conn)
        if sample_active:
            latency_stages.append(("recv", _ms_since(handle_start)))
        if not raw:
            return
        _bump("requests_total")
        _bump("bytes_in_total", len(raw))

        msg = icap_parser.parse_icap_message(raw)
        if msg is None:
            conn.sendall(icap_500("bad request"))
            return

        method = msg["method"]
        if method == "OPTIONS":
            conn.sendall(icap_options_response())
            return

        encap = msg["encapsulated"]
        body = msg["body"]
        headers = msg["headers"]
        is_preview = "preview" in headers
        preview_has_ieof = icap_parser.encapsulated_body_has_ieof(body, encap)

        if method == "REQMOD":
            _bump("requests_reqmod_total")
        elif method == "RESPMOD":
            _bump("requests_respmod_total")
            if is_preview:
                _bump("respmod_preview_total")
        else:
            conn.sendall(icap_500("method not supported"))
            return

        request_bytes, response_bytes, inspect_payload = _extract_message_parts(method, body, encap)
        if not inspect_payload:
            _send_allow(conn, "empty")
            return

        if method == "REQMOD":
            should_bypass, bypass_reason = _reqmod_should_bypass(request_bytes)
            if should_bypass:
                _bump("reqmod_bypassed_total")
                _bump("reqmod_bypassed_static_total")
                _bump("reqmod_bypassed_safe_get_total")
                _reqmod_maybe_log_bypass(request_id, bypass_reason)
                _send_allow(conn, bypass_reason)
                if sample_active:
                    total_ms = _ms_since(handle_start)
                    _bump("handle_total_ms_total", total_ms)
                    latency_stages.append(("bypass", total_ms))
                    _latency_log(request_id, method, latency_stages)
                return

        if method == "RESPMOD":
            should_scan, scan_reason = _response_should_scan(response_bytes, is_preview, preview_has_ieof)
            if not should_scan:
                _bump("respmod_skipped_total")
                logging.debug("RESPMOD skip rid=%s reason=%s bytes=%d preview=%s ieof=%s", request_id, scan_reason, len(response_bytes), is_preview, preview_has_ieof)
                _send_allow(conn, scan_reason)
                return
            _bump("respmod_scanned_total")

        client_ip = _safe_ipv4(headers.get("x-client-ip", "10.255.0.10"))
        target_ip = _safe_ipv4(headers.get("x-server-ip", "198.51.100.10"), default="198.51.100.10")
        source_port = _next_src_port()
        target_port = 80

        inspect_call_start = time.monotonic()
        result = inspect_http(
            method,
            request_bytes,
            response_bytes,
            client_ip,
            target_ip,
            source_port,
            target_port,
            request_id=request_id,
        )
        if sample_active:
            latency_stages.append(("inspect", _ms_since(inspect_call_start)))
        _handle_scan_result(conn, request_id, method, client_ip, result)
        total_ms = _ms_since(handle_start)
        _bump("handle_total_ms_total", total_ms)
        slow_ms = CFG.get("slow_request_log_ms", 0.0)
        if sample_active:
            latency_stages.append(("total", total_ms))
            _latency_log(request_id, method, latency_stages)
        elif slow_ms > 0.0 and total_ms >= slow_ms:
            logging.info("SLOW rid=%s method=%s total=%.1fms bytes=%d backend=%s", request_id, method, total_ms, len(raw), CFG.get("analysis_backend"))
    except TimeoutError as exc:
        _bump("read_timeouts_total")
        if CFG["log_incomplete_reads"]:
            logging.info("client/incomplete ICAP read rid=%s peer=%s reason=%s; applying fail policy", request_id, addr, exc)
        else:
            logging.debug("client/incomplete ICAP read rid=%s peer=%s reason=%s", request_id, addr, exc)
        try:
            _send_fail_policy(conn, request_id, "incomplete ICAP preview/read timeout")
        except OSError:
            pass
    except (ConnectionResetError, BrokenPipeError) as exc:
        _bump("client_aborts_total")
        if CFG["log_client_aborts"]:
            logging.info("client aborted ICAP connection rid=%s peer=%s reason=%s", request_id, addr, exc)
        else:
            logging.debug("client aborted ICAP connection rid=%s peer=%s reason=%s", request_id, addr, exc)
    except Exception:
        logging.error("connection error rid=%s peer=%s; using fail policy:\n%s", request_id, addr, traceback.format_exc())
        _bump("errors_total")
        try:
            _send_fail_policy(conn, request_id, "internal ICAP FlowBus bridge error")
        except OSError:
            pass
    finally:
        _WORKER_SEMAPHORE.release()
        try:
            conn.close()
        except OSError:
            pass


def _http_response(status, content_type, body):
    return (b"HTTP/1.1 " + status + b"\r\nContent-Type: " + content_type +
            b"\r\nContent-Length: " + str(len(body)).encode("ascii") +
            b"\r\n\r\n" + body)


def _metrics_avg(snapshot, total_key, count_key):
    count = float(snapshot.get(count_key, 0) or 0)
    if count <= 0.0:
        return 0.0
    return float(snapshot.get(total_key, 0.0) or 0.0) / count


def _metrics_body():
    with _STATS_LOCK:
        snapshot = dict(_STATS)
    lines = []
    for key in sorted(snapshot):
        lines.append("# TYPE icap_suricata_%s counter" % key)
        lines.append("icap_suricata_%s %s" % (key, snapshot[key]))
    lines.append("icap_suricata_workers %d" % CFG["workers"])
    lines.append("icap_suricata_fail_closed %d" % (1 if CFG["fail_closed"] else 0))
    lines.append("icap_suricata_backend_flowbus_live %d" % (1 if flowbus_orchestrator.backend_mode(CFG) == "live" else 0))
    lines.append("icap_suricata_respmod_max_scan_bytes %d" % CFG["respmod_max_scan_bytes"])
    lines.append("icap_suricata_respmod_scan_small_bodies_bytes %d" % CFG["respmod_scan_small_bodies_bytes"])
    lines.append("icap_suricata_icap_read_timeout_s %.3f" % CFG["icap_read_timeout_s"])
    lines.append("icap_suricata_preview_enabled %d" % (1 if CFG["preview_enabled"] else 0))
    lines.append("icap_suricata_preview_size %d" % CFG["preview_size"])
    lines.append("icap_suricata_flowbus_egress_probe %d" % (1 if CFG["flowbus_egress_probe"] else 0))
    lines.append("icap_suricata_flowbus_egress_grace_ms %.3f" % float(CFG.get("flowbus_egress_grace_ms", 0.0)))
    policy_label = str(CFG.get("flowbus_no_egress_policy", "allow")).replace('"', '_')
    lines.append('icap_suricata_flowbus_no_egress_policy{policy="%s"} 1' % policy_label)
    accept_methods_label = ",".join(str(item).upper() for item in CFG.get("flowbus_egress_accept_methods", []))
    lines.append('icap_suricata_flowbus_egress_accept_methods{methods="%s"} 1' % accept_methods_label.replace('"', '_'))
    tx_mode_label = str(CFG.get("flowbus_tx_mode", "host-interface")).replace('"', '_')
    lines.append('icap_suricata_flowbus_tx_mode{mode="%s"} 1' % tx_mode_label)
    lines.append("icap_suricata_flowbus_simulation_fallback %d" % (1 if CFG["flowbus_simulation_fallback"] else 0))
    lines.append("icap_suricata_log_client_aborts %d" % (1 if CFG["log_client_aborts"] else 0))
    req_count = max(1, int(snapshot.get("requests_reqmod_total", 0) or 0))
    flow_count = max(1, int(snapshot.get("flowbus_inspect_total", 0) or 0))
    lines.append("# TYPE icap_suricata_avg_flowbus_engine_acquire_ms gauge")
    lines.append("icap_suricata_avg_flowbus_engine_acquire_ms %.3f" % _metrics_avg(snapshot, "flowbus_engine_acquire_ms_total", "flowbus_inspect_total"))
    lines.append("# TYPE icap_suricata_avg_flowbus_build_ms gauge")
    lines.append("icap_suricata_avg_flowbus_build_ms %.3f" % _metrics_avg(snapshot, "flowbus_build_ms_total", "flowbus_inspect_total"))
    lines.append("# TYPE icap_suricata_avg_flowbus_emit_ms gauge")
    lines.append("icap_suricata_avg_flowbus_emit_ms %.3f" % _metrics_avg(snapshot, "flowbus_emit_ms_total", "flowbus_inspect_total"))
    lines.append("# TYPE icap_suricata_avg_flowbus_eve_wait_ms gauge")
    lines.append("icap_suricata_avg_flowbus_eve_wait_ms %.3f" % _metrics_avg(snapshot, "flowbus_eve_wait_ms_total", "flowbus_inspect_total"))
    lines.append("# TYPE icap_suricata_avg_flowbus_total_ms gauge")
    lines.append("icap_suricata_avg_flowbus_total_ms %.3f" % (float(snapshot.get("flowbus_total_ms_total", 0.0) or 0.0) / float(flow_count)))
    lines.append("# TYPE icap_suricata_reqmod_bypass_ratio gauge")
    lines.append("icap_suricata_reqmod_bypass_ratio %.6f" % (float(snapshot.get("reqmod_bypassed_total", 0) or 0) / float(req_count)))
    lines.append("icap_suricata_log_incomplete_reads %d" % (1 if CFG["log_incomplete_reads"] else 0))
    lines.append("icap_suricata_log_monitor_alerts %d" % (1 if CFG["log_monitor_alerts"] else 0))
    lines.append("icap_suricata_reqmod_static_bypass_enabled %d" % (1 if CFG["reqmod_static_bypass_enabled"] else 0))
    lines.append("icap_suricata_reqmod_static_bypass_extensions %d" % len(_STATIC_BYPASS_EXTENSIONS_CACHE))
    lines.append("icap_suricata_latency_sample_every %d" % CFG["latency_sample_every"])
    lines.append("icap_suricata_slow_request_log_ms %.1f" % CFG["slow_request_log_ms"])
    lines.extend(flowbus_engine_pool.metrics_lines(_FLOWBUS_POOL, "icap_suricata"))
    if _EVE_INDEX is not None:
        lines.extend(eve_event_index.metrics_lines(_EVE_INDEX, "icap_suricata"))
    return ("\n".join(lines) + "\n").encode("utf-8")


def _serve_metrics(host, port):
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((host, port))
    server.listen(16)
    logging.info("health/metrics endpoint on %s:%d", host, port)
    while True:
        conn, _addr = server.accept()
        try:
            data = conn.recv(4096)
            path = b"/"
            if b" " in data:
                path = data.split(b" ", 2)[1]
            if path == b"/healthz":
                healthy = flowbus_engine_pool.health(_FLOWBUS_POOL)
                body_obj = {
                    "healthy": bool(healthy),
                    "backend": CFG.get("analysis_backend"),
                    "engine_pool_size": flowbus_engine_pool.pool_size(_FLOWBUS_POOL),
                    "eve_index": bool(_EVE_INDEX is not None and _EVE_INDEX.get("started")),
                }
                body = json.dumps(body_obj, separators=(",", ":")).encode("utf-8")
                status = b"200 OK" if healthy else b"503 Service Unavailable"
                conn.sendall(_http_response(status, b"application/json", body))
            elif path == b"/metrics":
                conn.sendall(_http_response(b"200 OK", b"text/plain; version=0.0.4", _metrics_body()))
            else:
                conn.sendall(_http_response(b"404 Not Found", b"text/plain", b"not found\n"))
        except OSError:
            pass
        finally:
            try:
                conn.close()
            except OSError:
                pass


def main():
    setup_logging()
    if _EVE_INDEX is not None:
        eve_event_index.start(_EVE_INDEX)
    logging.info(
        "starting Path-B ICAP/Suricata v8.0 bind=%s:%d health=%s:%d workers=%d preview_enabled=%s preview=%d read_timeout=%.3fs backend=%s flowbus_pool=%d scheduler=%s egress_probe=%s sim_fallback=%s reqmod_static_bypass=%s latency_sample_every=%d fail_closed=%s sid_ranges=%s",
        CFG["bind"], CFG["port"], CFG["health_bind"], CFG["health_port"],
        CFG["workers"], CFG["preview_enabled"], CFG["preview_size"], CFG["icap_read_timeout_s"], CFG["analysis_backend"],
        flowbus_engine_pool.pool_size(_FLOWBUS_POOL), CFG["suricata_engine_scheduler"], CFG["flowbus_egress_probe"], CFG["flowbus_simulation_fallback"],
        CFG["reqmod_static_bypass_enabled"], CFG["latency_sample_every"], CFG["fail_closed"], CFG["block_sid_ranges"],
    )

    metrics_thread = threading.Thread(target=functools.partial(_serve_metrics, CFG["health_bind"], CFG["health_port"]), daemon=True)
    metrics_thread.start()

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((CFG["bind"], CFG["port"]))
    server.listen(max(16, CFG["workers"] * 4))
    logging.info("ICAP listener ready")

    while True:
        try:
            conn, addr = server.accept()
        except KeyboardInterrupt:
            break
        thread = threading.Thread(target=functools.partial(handle_connection, conn, addr), daemon=True)
        thread.start()


if __name__ == "__main__":
    main()
