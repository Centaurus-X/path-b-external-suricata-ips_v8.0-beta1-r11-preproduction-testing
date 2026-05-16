#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Path-B v8.0 event-driven EVE index.

A background tailer reads Suricata EVE files and wakes ICAP request handlers via
a condition variable. Request handlers no longer poll eve.json directly in the
hot path. The implementation is functional and dictionary based.
"""
import json
import os
import threading
import time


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


def _unique_paths(paths):
    out = []
    for path in paths:
        text = str(path or "").strip()
        if text and text not in out:
            out.append(text)
    return out


def build_index(paths, poll_s=None, max_events=None):
    lock = threading.RLock()
    return {
        "paths": _unique_paths(paths),
        "positions": {},
        "events": [],
        "lock": lock,
        "condition": threading.Condition(lock),
        "poll_s": float(poll_s if poll_s is not None else _env_float("EVE_EVENT_POLL_S", 0.02)),
        "max_events": int(max_events if max_events is not None else _env_int("EVE_EVENT_INDEX_MAX_EVENTS", 8192)),
        "started": False,
        "stop": False,
        "thread": None,
        "read_lines_total": 0,
        "json_errors_total": 0,
        "events_total": 0,
        "wakeups_total": 0,
    }


def _read_new_lines(path, last_pos):
    if not os.path.exists(path):
        return [], last_pos
    size = os.path.getsize(path)
    safe_pos = int(last_pos or 0)
    if size < safe_pos:
        safe_pos = 0
    if size == safe_pos:
        return [], safe_pos
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        handle.seek(safe_pos)
        data = handle.read()
    return data.splitlines(), size


def _json_or_none(line):
    try:
        return json.loads(line)
    except (json.JSONDecodeError, ValueError):
        return None


def _append_event(index, path, event):
    event["_pathb_eve_path"] = path
    event["_pathb_seen_monotonic"] = time.monotonic()
    with index["condition"]:
        index["events"].append(event)
        max_events = max(128, int(index.get("max_events", 8192)))
        if len(index["events"]) > max_events:
            del index["events"][:len(index["events"]) - max_events]
        index["events_total"] = int(index.get("events_total", 0)) + 1
        index["wakeups_total"] = int(index.get("wakeups_total", 0)) + 1
        index["condition"].notify_all()


def _tail_path_once(index, path):
    last_pos = int(index.get("positions", {}).get(path, 0) or 0)
    try:
        lines, new_pos = _read_new_lines(path, last_pos)
    except OSError:
        return
    index["positions"][path] = new_pos
    if not lines:
        return
    index["read_lines_total"] = int(index.get("read_lines_total", 0)) + len(lines)
    for line in lines:
        if not line.strip():
            continue
        event = _json_or_none(line)
        if event is None:
            index["json_errors_total"] = int(index.get("json_errors_total", 0)) + 1
            continue
        _append_event(index, path, event)


def _tail_loop(index):
    while not index.get("stop", False):
        paths = list(index.get("paths", ()))
        for path in paths:
            _tail_path_once(index, path)
        time.sleep(max(0.001, float(index.get("poll_s", 0.02))))


def start(index):
    with index["lock"]:
        if index.get("started"):
            return index
        index["stop"] = False
        thread = threading.Thread(target=_tail_loop, args=(index,), daemon=True)
        index["thread"] = thread
        index["started"] = True
        thread.start()
    return index


def stop(index):
    with index["condition"]:
        index["stop"] = True
        index["condition"].notify_all()
    thread = index.get("thread")
    if thread is not None:
        thread.join(timeout=1.0)
    with index["lock"]:
        index["started"] = False
        index["thread"] = None


def cursor(index):
    with index["lock"]:
        return len(index.get("events", ()))


def _slice_from_cursor(index, start_cursor):
    events = index.get("events", [])
    safe_cursor = int(start_cursor or 0)
    if safe_cursor < 0:
        safe_cursor = 0
    if safe_cursor > len(events):
        safe_cursor = len(events)
    return events[safe_cursor:], len(events)



def scan_for_policy_match(index, predicate, block_predicate, start_cursor=None):
    current_cursor = cursor(index) if start_cursor is None else int(start_cursor)
    first_match = None
    block_match = None
    with index["condition"]:
        new_events, current_cursor = _slice_from_cursor(index, current_cursor)
        for event in new_events:
            if not predicate(event):
                continue
            if first_match is None:
                first_match = event
            if block_predicate(event):
                block_match = event
                break
    if block_match is not None:
        return block_match, current_cursor
    return first_match, current_cursor

def wait_for_policy_match(index, predicate, block_predicate, deadline_monotonic, start_cursor=None):
    current_cursor = cursor(index) if start_cursor is None else int(start_cursor)
    first_match = None
    while time.monotonic() < deadline_monotonic:
        with index["condition"]:
            new_events, current_cursor = _slice_from_cursor(index, current_cursor)
            for event in new_events:
                if not predicate(event):
                    continue
                if first_match is None:
                    first_match = event
                if block_predicate(event):
                    return event
            remaining = max(0.0, deadline_monotonic - time.monotonic())
            if remaining <= 0.0:
                break
            index["condition"].wait(timeout=min(remaining, max(0.001, float(index.get("poll_s", 0.02)))))
    return first_match


def metrics_lines(index, prefix):
    with index["lock"]:
        event_count = len(index.get("events", ()))
        read_lines = int(index.get("read_lines_total", 0))
        json_errors = int(index.get("json_errors_total", 0))
        events_total = int(index.get("events_total", 0))
        wakeups = int(index.get("wakeups_total", 0))
        started = 1 if index.get("started") else 0
    return [
        "%s_eve_event_index_started %d" % (prefix, started),
        "%s_eve_event_index_events_buffered %d" % (prefix, event_count),
        "%s_eve_event_index_read_lines_total %d" % (prefix, read_lines),
        "%s_eve_event_index_json_errors_total %d" % (prefix, json_errors),
        "%s_eve_event_index_events_total %d" % (prefix, events_total),
        "%s_eve_event_index_wakeups_total %d" % (prefix, wakeups),
    ]
