#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Path-B v8.0 Analysis-Orchestrator.

Provides one deterministic ICAP-facing verdict interface while the analysis
backend may run simulated or live FlowBus work internally. The old file-based
The legacy file-queue path is intentionally absent.
"""
import time

import eve_correlator
import eve_event_index
import flowbus_engine_pool
import flowbus_live
import virtual_flowbus


def _ms_since(start):
    return (time.monotonic() - start) * 1000.0


def _remaining_ms(deadline):
    return max(0.0, (deadline - time.monotonic()) * 1000.0)


def _cfg_bool(cfg, key, default=False):
    value = cfg.get(key)
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _cfg_float(cfg, key, default):
    try:
        return float(cfg.get(key, default))
    except (TypeError, ValueError):
        return default


def _cfg_int(cfg, key, default):
    try:
        return int(cfg.get(key, default))
    except (TypeError, ValueError):
        return default


def _cfg_csv_upper(cfg, key, default):
    value = cfg.get(key)
    if value is None:
        value = default
    if isinstance(value, (list, tuple, set)):
        raw_items = value
    else:
        raw_items = str(value or "").split(",")
    out = []
    for item in raw_items:
        text = str(item or "").strip().upper()
        if text and text not in out:
            out.append(text)
    return out


def _egress_accept_enabled(cfg, method):
    methods = _cfg_csv_upper(cfg, "flowbus_egress_accept_methods", "REQMOD")
    method_upper = str(method or "").upper()
    return "ALL" in methods or method_upper in methods


def backend_mode(cfg):
    backend = str(cfg.get("analysis_backend", "flowbus-sim")).strip().lower()
    if backend in ("flowbus-live", "virtual-flowbus-live", "live"):
        return "live"
    return "sim"


def wait_timeout_for_method(cfg, method):
    if method == "RESPMOD":
        return _cfg_int(cfg, "respmod_wait_timeout_ms", _cfg_int(cfg, "wait_timeout_ms", 400))
    if method == "REQMOD":
        return _cfg_int(cfg, "reqmod_wait_timeout_ms", _cfg_int(cfg, "wait_timeout_ms", 500))
    return _cfg_int(cfg, "wait_timeout_ms", 500)


def _verdict_from_event(block_predicate, event, reason, backend, engine, flow, timings_ms, egress_seen=False):
    identity = flow.get("identity", {}) if isinstance(flow, dict) else {}
    if event is None:
        return {
            "status": "allow",
            "reason": reason,
            "backend": backend,
            "engine": engine.get("name") if isinstance(engine, dict) else "none",
            "event": None,
            "egress_seen": bool(egress_seen),
            "flow": identity,
            "timings_ms": timings_ms,
        }
    if block_predicate(event):
        return {
            "status": "block",
            "reason": "policy-block",
            "backend": backend,
            "engine": engine.get("name") if isinstance(engine, dict) else "none",
            "event": event,
            "egress_seen": bool(egress_seen),
            "flow": identity,
            "timings_ms": timings_ms,
        }
    return {
        "status": "allow",
        "reason": "alert-log-only",
        "backend": backend,
        "engine": engine.get("name") if isinstance(engine, dict) else "none",
        "event": event,
        "egress_seen": bool(egress_seen),
        "flow": identity,
        "timings_ms": timings_ms,
    }


def _fail_verdict(status, reason, backend, engine, timings_ms):
    return {
        "status": status,
        "reason": reason,
        "backend": backend,
        "engine": engine.get("name") if isinstance(engine, dict) else "none",
        "event": None,
        "egress_seen": False,
        "flow": {},
        "timings_ms": timings_ms,
    }


def _flow_predicate(flow):
    identity = flow.get("identity", {}) if isinstance(flow, dict) else {}
    community_id = identity.get("community_id")
    src_port = identity.get("src_port")
    request_id = identity.get("request_id")
    combined = eve_correlator.alert_predicate_combined(community_id, src_port)
    return eve_correlator.alert_predicate_flowbus(request_id, combined)


def _simulate_flow(block_predicate, method, request_id, request_bytes, response_bytes, src_ip, dst_ip, src_port, dst_port, engine, backend, timings_ms):
    build_start = time.monotonic()
    event, flow = virtual_flowbus.inspect_simulated(
        method,
        request_id,
        request_bytes,
        response_bytes,
        src_ip,
        dst_ip,
        src_port,
        dst_port,
    )
    timings_ms["build_emit_ms"] = _ms_since(build_start)
    if event is not None:
        flowbus_engine_pool.note_eve(engine, True)
    else:
        flowbus_engine_pool.note_eve(engine, False)
    return _verdict_from_event(block_predicate, event, "clean-flow", backend, engine, flow, timings_ms, egress_seen=True)


def _egress_endpoint_for_method(engine, method):
    return flowbus_live.egress_endpoint_for_method(engine, method)


def _scan_event_index_once(event_index, predicate, block_predicate, current_cursor, first_match):
    if event_index is None:
        return first_match, current_cursor, None
    event, updated_cursor = eve_event_index.scan_for_policy_match(
        event_index,
        predicate,
        block_predicate,
        start_cursor=current_cursor,
    )
    if event is not None and first_match is None:
        first_match = event
    return first_match, updated_cursor, event


def _wait_live_event_or_egress(cfg, event_index, predicate, block_predicate, deadline, event_cursor, egress_probe, egress_accept_enabled):
    first_match = None
    current_cursor = event_cursor
    poll_s = max(0.001, _cfg_float(cfg, "flowbus_verdict_poll_s", 0.005))
    grace_ms = max(0.0, _cfg_float(cfg, "flowbus_egress_grace_ms", 15.0))
    while time.monotonic() < deadline:
        first_match, current_cursor, event = _scan_event_index_once(
            event_index,
            predicate,
            block_predicate,
            current_cursor,
            first_match,
        )
        if event is not None and block_predicate(event):
            return event, False, "suricata-drop-event"

        if egress_probe is not None and egress_probe.get("seen", False):
            if not egress_accept_enabled:
                remaining = max(0.0, deadline - time.monotonic())
                if remaining <= 0.0:
                    break
                time.sleep(min(remaining, poll_s))
                continue
            grace_deadline = min(deadline, time.monotonic() + (grace_ms / 1000.0))
            while time.monotonic() < grace_deadline:
                first_match, current_cursor, event = _scan_event_index_once(
                    event_index,
                    predicate,
                    block_predicate,
                    current_cursor,
                    first_match,
                )
                if event is not None and block_predicate(event):
                    return event, True, "suricata-drop-event-after-egress"
                remaining_grace = max(0.0, grace_deadline - time.monotonic())
                if remaining_grace <= 0.0:
                    break
                time.sleep(min(remaining_grace, poll_s))
            return first_match, True, "suricata-egress-accepted"

        remaining = max(0.0, deadline - time.monotonic())
        if remaining <= 0.0:
            break
        time.sleep(min(remaining, poll_s))
    return first_match, bool(egress_probe is not None and egress_probe.get("seen", False)), "suricata-deadline"


def _live_flow(cfg, pool_context, block_predicate, method, request_id, request_bytes, response_bytes, src_ip, dst_ip, src_port, dst_port, engine, backend, timings_ms, deadline):
    build_start = time.monotonic()
    flow = virtual_flowbus.build_flow_record(
        method,
        request_id,
        request_bytes,
        response_bytes,
        src_ip,
        dst_ip,
        src_port,
        dst_port,
    )
    timings_ms["flow_build_ms"] = _ms_since(build_start)

    event_index = pool_context.get("eve_index") if isinstance(pool_context, dict) else None
    event_cursor = eve_event_index.cursor(event_index) if event_index is not None else None
    predicate = _flow_predicate(flow)
    egress_probe = None
    egress_seen = False

    if _cfg_bool(cfg, "flowbus_egress_probe", True):
        probe_iface, probe_netns = _egress_endpoint_for_method(engine, method)
        try:
            egress_probe = flowbus_live.start_egress_probe(probe_iface, request_id, deadline, netns=probe_netns)
        except OSError as exc:
            timings_ms["egress_probe_error_ms"] = 0.0
            if not _cfg_bool(cfg, "flowbus_simulation_fallback", False):
                return _fail_verdict("fail-open", "egress-probe-unavailable:%s" % exc, backend, engine, timings_ms)

    try:
        emit_start = time.monotonic()
        emitted = flowbus_live.emit_flow(
            engine,
            flow,
            inter_packet_sleep_s=max(0.0, _cfg_float(cfg, "flowbus_inter_packet_sleep_us", 0.0)) / 1000000.0,
        )
        timings_ms["flow_emit_ms"] = _ms_since(emit_start)
        timings_ms["flow_packets"] = emitted
        flowbus_engine_pool.note_emit(engine, emitted)
    except OSError as exc:
        timings_ms["flow_emit_ms"] = timings_ms.get("flow_emit_ms", 0.0)
        if _cfg_bool(cfg, "flowbus_simulation_fallback", False):
            flowbus_engine_pool.note_fallback_sim(engine)
            fallback = _simulate_flow(block_predicate, method, request_id, request_bytes, response_bytes, src_ip, dst_ip, src_port, dst_port, engine, "flowbus-sim-fallback", timings_ms)
            fallback["reason"] = "live-unavailable-simulated:%s" % exc
            return fallback
        return _fail_verdict("fail-open", "flowbus-live-emit-failed:%s" % exc, backend, engine, timings_ms)

    verdict_wait_start = time.monotonic()
    event = None
    wait_reason = "suricata-deadline"
    if event_index is not None:
        event, egress_seen, wait_reason = _wait_live_event_or_egress(
            cfg,
            event_index,
            predicate,
            block_predicate,
            deadline,
            event_cursor,
            egress_probe,
            _egress_accept_enabled(cfg, method),
        )
    else:
        timeout_ms = int(_remaining_ms(deadline))
        event = eve_correlator.wait_for_policy_match(
            engine.get("eve_path"),
            predicate,
            block_predicate,
            timeout_ms=timeout_ms,
            poll_ms=max(1, _cfg_int(cfg, "eve_event_poll_ms", 20)),
        )
        wait_reason = "suricata-drop-event" if event is not None and block_predicate(event) else "suricata-deadline"
    timings_ms["eve_wait_ms"] = _ms_since(verdict_wait_start)
    flowbus_engine_pool.note_eve(engine, event is not None)

    if egress_probe is not None:
        egress_seen = bool(egress_probe.get("seen", False))
        flowbus_engine_pool.note_egress(engine, egress_seen)
        flowbus_live.stop_egress_probe(egress_probe)

    if event is not None and block_predicate(event):
        return _verdict_from_event(block_predicate, event, "suricata-ips-drop", backend, engine, flow, timings_ms, egress_seen=egress_seen)
    if egress_probe is not None and egress_seen:
        return _verdict_from_event(block_predicate, event, "suricata-ips-egress-allow", backend, engine, flow, timings_ms, egress_seen=True)
    if event is None and egress_probe is not None and not egress_seen:
        policy = str(cfg.get("flowbus_no_egress_policy", "block")).strip().lower()
        if policy in ("block", "fail-closed", "closed"):
            synthetic_event = {
                "event_type": "alert",
                "pathb_request_id": flow.get("identity", {}).get("request_id") if isinstance(flow, dict) else "",
                "alert": {
                    "signature_id": 9100999,
                    "signature": "PROXYLAB-ICAP FlowBus no-egress policy block",
                    "severity": 1,
                    "action": "blocked",
                    "metadata": {"proxylab_policy": ["block"], "proxylab_evidence": ["no_egress"]},
                },
                "verdict": {"action": "drop"},
            }
            return _verdict_from_event(block_predicate, synthetic_event, "suricata-ips-no-egress-block", backend, engine, flow, timings_ms, egress_seen=False)
        return _verdict_from_event(block_predicate, None, "suricata-ips-no-egress-allow", backend, engine, flow, timings_ms, egress_seen=False)
    reason = wait_reason if event is None else "live-eve-alert"
    return _verdict_from_event(block_predicate, event, reason, backend, engine, flow, timings_ms, egress_seen=egress_seen)


def inspect_http(cfg, pool, pool_context, block_predicate, method, request_id, request_bytes, response_bytes, src_ip, dst_ip, src_port, dst_port):
    total_start = time.monotonic()
    backend = backend_mode(cfg)
    wait_ms = max(1, wait_timeout_for_method(cfg, method))
    deadline = time.monotonic() + (wait_ms / 1000.0)
    timings_ms = {"deadline_ms": float(wait_ms)}

    acquire_start = time.monotonic()
    engine = flowbus_engine_pool.acquire_engine(pool, min(wait_ms / 1000.0, _cfg_float(cfg, "socket_timeout_s", 2.0)))
    timings_ms["engine_acquire_ms"] = _ms_since(acquire_start)
    if engine is None:
        timings_ms["total_ms"] = _ms_since(total_start)
        return _fail_verdict("fail-open", "flowbus-engine-busy", backend, {}, timings_ms)

    ok = True
    try:
        if backend == "sim" or engine.get("mode") == "sim":
            verdict = _simulate_flow(block_predicate, method, request_id, request_bytes, response_bytes, src_ip, dst_ip, src_port, dst_port, engine, "flowbus-sim", timings_ms)
        else:
            verdict = _live_flow(cfg, pool_context, block_predicate, method, request_id, request_bytes, response_bytes, src_ip, dst_ip, src_port, dst_port, engine, "flowbus-live", timings_ms, deadline)
        timings_ms["total_ms"] = _ms_since(total_start)
        verdict["timings_ms"] = timings_ms
        return verdict
    except Exception as exc:
        ok = False
        timings_ms["total_ms"] = _ms_since(total_start)
        return _fail_verdict("fail-open", "flowbus-internal-error:%s" % exc, backend, engine, timings_ms)
    finally:
        flowbus_engine_pool.release_engine(pool, engine, ok=ok)
