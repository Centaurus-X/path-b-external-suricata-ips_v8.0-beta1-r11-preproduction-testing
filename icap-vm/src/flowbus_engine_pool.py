#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Path-B v8.0 FlowBus engine pool.

Each engine represents one Suricata FlowBus lane. A lane consists of the
Suricata-facing interface pair and, in live endpoint mode, the two virtual
endpoint namespaces from which synthetic packets are injected.

SURICATA_ENGINE_POOL format for v8.0-beta1-r10:

    name|client_iface|server_iface|eve_path|concurrency|mode[|client_ns|client_ns_iface|server_ns|server_ns_iface|tx_mode]

The first six fields are backward-compatible with r8. If the extended fields
are omitted, the defaults are read from FLOWBUS_* variables.
"""
import os
import re
import socket
import threading
import time

_SAFE_LABEL_RE = re.compile(r"[^a-zA-Z0-9_:-]+")
_VALID_MODES = set(["sim", "simulation", "live"])
_VALID_TX_MODES = set(["host-interface", "netns-endpoint"])


def _env_int(name, default):
    try:
        return int(os.environ.get(name, str(default)))
    except (TypeError, ValueError):
        return default


def _text_or_default(value, default):
    text = str(value or "").strip()
    if not text:
        return default
    return text


def _safe_name(value, default):
    text = _text_or_default(value, default)
    text = _SAFE_LABEL_RE.sub("_", text)
    text = text.strip("_")
    if not text:
        return default
    return text


def _mode_or_default(value, default):
    text = str(value or "").strip().lower()
    if text in _VALID_MODES:
        if text == "simulation":
            return "sim"
        return text
    return default


def _tx_mode_or_default(value, default):
    text = str(value or "").strip().lower()
    if text in _VALID_TX_MODES:
        return text
    return default


def _parse_int_text(value, default):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def _default_tx_mode():
    return os.environ.get("FLOWBUS_TX_MODE", "netns-endpoint").strip().lower() or "netns-endpoint"


def _engine_spec(name, client_iface, server_iface, eve_path, concurrency, mode, client_ns, client_ns_iface, server_ns, server_ns_iface, tx_mode):
    safe_concurrency = max(1, int(concurrency or 1))
    safe_mode = _mode_or_default(mode, "sim")
    safe_tx_mode = _tx_mode_or_default(tx_mode, "netns-endpoint")
    return {
        "name": _safe_name(name, "engine"),
        "client_iface": client_iface,
        "server_iface": server_iface,
        "eve_path": eve_path,
        "concurrency": safe_concurrency,
        "mode": safe_mode,
        "client_ns": client_ns,
        "client_ns_iface": client_ns_iface,
        "server_ns": server_ns,
        "server_ns_iface": server_ns_iface,
        "tx_mode": safe_tx_mode,
        "semaphore": threading.BoundedSemaphore(safe_concurrency),
        "lock": threading.RLock(),
        "tx_sockets": {},
        "rx_sockets": {},
        "inflight": 0,
        "acquired_total": 0,
        "released_total": 0,
        "selection_total": 0,
        "emit_total": 0,
        "egress_seen_total": 0,
        "egress_timeout_total": 0,
        "eve_match_total": 0,
        "eve_timeout_total": 0,
        "fallback_sim_total": 0,
        "error_total": 0,
        "last_acquired_monotonic": 0.0,
        "last_error_monotonic": 0.0,
    }


def _backend_mode_from_cfg(cfg):
    backend = str(cfg.get("analysis_backend", os.environ.get("ANALYSIS_BACKEND", "flowbus-sim"))).strip().lower()
    if backend in ("flowbus-live", "virtual-flowbus-live", "live"):
        return "live"
    return "sim"


def _single_engine_from_cfg(cfg):
    return _engine_spec(
        "fb0",
        cfg.get("flowbus_client_iface", os.environ.get("FLOWBUS_CLIENT_IFACE", "pbfb_suri_a")),
        cfg.get("flowbus_server_iface", os.environ.get("FLOWBUS_SERVER_IFACE", "pbfb_suri_b")),
        cfg.get("eve_path", os.environ.get("EVE_PATH", "/var/log/suricata-icap/eve.json")),
        cfg.get("flowbus_engine_concurrency", _env_int("FLOWBUS_ENGINE_CONCURRENCY", cfg.get("workers", 8))),
        _backend_mode_from_cfg(cfg),
        cfg.get("flowbus_client_ns", os.environ.get("FLOWBUS_CLIENT_NS", "pbfb-client")),
        cfg.get("flowbus_client_ns_iface", os.environ.get("FLOWBUS_CLIENT_NS_IFACE", "pbfb_a0")),
        cfg.get("flowbus_server_ns", os.environ.get("FLOWBUS_SERVER_NS", "pbfb-server")),
        cfg.get("flowbus_server_ns_iface", os.environ.get("FLOWBUS_SERVER_NS_IFACE", "pbfb_b0")),
        cfg.get("flowbus_tx_mode", _default_tx_mode()),
    )


def _derive_engine_from_parts(index, parts, cfg):
    default = _single_engine_from_cfg(cfg)
    name = _safe_name(parts[0] if len(parts) > 0 else "", "fb%d" % index)
    client_iface = _text_or_default(parts[1] if len(parts) > 1 else "", default["client_iface"])
    server_iface = _text_or_default(parts[2] if len(parts) > 2 else "", default["server_iface"])
    eve_path = _text_or_default(parts[3] if len(parts) > 3 else "", default["eve_path"])
    concurrency = _parse_int_text(parts[4] if len(parts) > 4 else "", default["concurrency"])
    mode = _mode_or_default(parts[5] if len(parts) > 5 else "", default["mode"])
    client_ns = _text_or_default(parts[6] if len(parts) > 6 else "", default["client_ns"])
    client_ns_iface = _text_or_default(parts[7] if len(parts) > 7 else "", default["client_ns_iface"])
    server_ns = _text_or_default(parts[8] if len(parts) > 8 else "", default["server_ns"])
    server_ns_iface = _text_or_default(parts[9] if len(parts) > 9 else "", default["server_ns_iface"])
    tx_mode = _tx_mode_or_default(parts[10] if len(parts) > 10 else "", default["tx_mode"])
    return _engine_spec(name, client_iface, server_iface, eve_path, concurrency, mode, client_ns, client_ns_iface, server_ns, server_ns_iface, tx_mode)


def parse_engine_pool_spec(raw, cfg):
    engines = []
    text = str(raw or "").strip()
    if not text:
        return engines
    for index, item in enumerate(text.split(",")):
        stripped = item.strip()
        if not stripped:
            continue
        parts = [part.strip() for part in stripped.split("|")]
        engines.append(_derive_engine_from_parts(index, parts, cfg))
    return engines


def build_pool(cfg):
    raw = cfg.get("suricata_engine_pool", os.environ.get("SURICATA_ENGINE_POOL", ""))
    engines = parse_engine_pool_spec(raw, cfg)
    if not engines:
        engines = [_single_engine_from_cfg(cfg)]
    scheduler = str(cfg.get("suricata_engine_scheduler", os.environ.get("SURICATA_ENGINE_SCHEDULER", "least-inflight"))).strip().lower()
    if scheduler not in ("least-inflight", "round-robin"):
        scheduler = "least-inflight"
    return {
        "engines": engines,
        "lock": threading.RLock(),
        "scheduler": scheduler,
        "rr_index": 0,
        "acquire_timeout_total": 0,
        "created_monotonic": time.monotonic(),
    }


def pool_size(pool):
    return len(pool.get("engines", ()))


def eve_paths(pool):
    paths = []
    for engine in pool.get("engines", ()):
        path = str(engine.get("eve_path", "")).strip()
        if path and path not in paths:
            paths.append(path)
    return paths


def _engine_inflight_sort_key(engine):
    return (int(engine.get("inflight", 0)), str(engine.get("name", "")))


def _candidate_order_least_inflight(engines):
    return sorted(engines, key=_engine_inflight_sort_key)


def _candidate_order_round_robin(pool, engines):
    count = len(engines)
    if count <= 0:
        return []
    start = int(pool.get("rr_index", 0)) % count
    ordered = []
    for offset in range(count):
        ordered.append(engines[(start + offset) % count])
    pool["rr_index"] = (start + 1) % count
    return ordered


def _candidate_order(pool):
    engines = list(pool.get("engines", ()))
    if pool.get("scheduler") == "round-robin":
        return _candidate_order_round_robin(pool, engines)
    return _candidate_order_least_inflight(engines)


def _try_acquire_candidate(pool):
    with pool["lock"]:
        ordered = _candidate_order(pool)
        for engine in ordered:
            acquired = engine["semaphore"].acquire(blocking=False)
            if not acquired:
                continue
            engine["inflight"] = int(engine.get("inflight", 0)) + 1
            engine["acquired_total"] = int(engine.get("acquired_total", 0)) + 1
            engine["selection_total"] = int(engine.get("selection_total", 0)) + 1
            engine["last_acquired_monotonic"] = time.monotonic()
            return engine
    return None


def acquire_engine(pool, timeout_s):
    deadline = time.monotonic() + max(0.001, float(timeout_s or 0.001))
    while time.monotonic() < deadline:
        engine = _try_acquire_candidate(pool)
        if engine is not None:
            return engine
        time.sleep(0.001)
    with pool["lock"]:
        pool["acquire_timeout_total"] = int(pool.get("acquire_timeout_total", 0)) + 1
    return None


def release_engine(pool, engine, ok=True):
    if engine is None:
        return
    with pool["lock"]:
        engine["inflight"] = max(0, int(engine.get("inflight", 0)) - 1)
        engine["released_total"] = int(engine.get("released_total", 0)) + 1
        if not ok:
            engine["error_total"] = int(engine.get("error_total", 0)) + 1
            engine["last_error_monotonic"] = time.monotonic()
        try:
            engine["semaphore"].release()
        except ValueError:
            engine["error_total"] = int(engine.get("error_total", 0)) + 1


def note_emit(engine, count):
    engine["emit_total"] = int(engine.get("emit_total", 0)) + int(count or 0)


def note_egress(engine, seen):
    if seen:
        engine["egress_seen_total"] = int(engine.get("egress_seen_total", 0)) + 1
    else:
        engine["egress_timeout_total"] = int(engine.get("egress_timeout_total", 0)) + 1


def note_eve(engine, matched):
    if matched:
        engine["eve_match_total"] = int(engine.get("eve_match_total", 0)) + 1
    else:
        engine["eve_timeout_total"] = int(engine.get("eve_timeout_total", 0)) + 1


def note_fallback_sim(engine):
    engine["fallback_sim_total"] = int(engine.get("fallback_sim_total", 0)) + 1


def _interface_exists(iface):
    if not iface:
        return False
    try:
        socket.if_nametoindex(str(iface))
        return True
    except OSError:
        return False


def _netns_exists(name):
    text = str(name or "").strip()
    if not text:
        return False
    return os.path.exists(os.path.join("/run/netns", text))


def _engine_live_healthy(engine):
    if engine.get("mode") != "live":
        return True
    if not (_interface_exists(engine.get("client_iface")) and _interface_exists(engine.get("server_iface"))):
        return False
    if engine.get("tx_mode") == "netns-endpoint":
        return _netns_exists(engine.get("client_ns")) and _netns_exists(engine.get("server_ns"))
    return True


def health(pool):
    healthy_count = 0
    for engine in pool.get("engines", ()):
        if _engine_live_healthy(engine):
            healthy_count += 1
    return healthy_count > 0


def snapshot(pool):
    with pool["lock"]:
        engines = []
        for engine in pool.get("engines", ()):
            item = {}
            for key in sorted(engine.keys()):
                if key in ("semaphore", "lock", "tx_sockets", "rx_sockets"):
                    continue
                value = engine[key]
                if isinstance(value, (str, int, float, bool)):
                    item[key] = value
            engines.append(item)
        return {
            "scheduler": pool.get("scheduler", "least-inflight"),
            "size": len(engines),
            "acquire_timeout_total": int(pool.get("acquire_timeout_total", 0)),
            "engines": engines,
        }


def _metric_name_part(value):
    return _safe_name(value, "engine")


def metrics_lines(pool, prefix):
    snap = snapshot(pool)
    lines = []
    lines.append("%s_flowbus_engine_pool_size %d" % (prefix, snap["size"]))
    lines.append("%s_flowbus_engine_pool_acquire_timeout_total %d" % (prefix, snap["acquire_timeout_total"]))
    for engine in snap["engines"]:
        name = _metric_name_part(engine.get("name", "engine"))
        mode = _metric_name_part(engine.get("mode", "sim"))
        tx_mode = _metric_name_part(engine.get("tx_mode", "host-interface"))
        label = '{engine="%s",mode="%s",tx_mode="%s"}' % (name, mode, tx_mode)
        for key in (
            "inflight",
            "concurrency",
            "acquired_total",
            "released_total",
            "selection_total",
            "emit_total",
            "egress_seen_total",
            "egress_timeout_total",
            "eve_match_total",
            "eve_timeout_total",
            "fallback_sim_total",
            "error_total",
        ):
            value = engine.get(key, 0)
            lines.append("%s_flowbus_engine_%s%s %s" % (prefix, key, label, value))
    return lines
