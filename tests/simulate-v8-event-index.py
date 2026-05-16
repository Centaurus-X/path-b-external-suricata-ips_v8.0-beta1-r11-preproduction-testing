#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Path-B v8 event-driven EVE index simulation."""
import json
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "icap-vm", "src")
sys.path.insert(0, SRC)

import eve_correlator
import eve_event_index


def main():
    tmpdir = tempfile.mkdtemp(prefix="pathb-v8-eve-")
    eve_path = os.path.join(tmpdir, "eve.json")
    open(eve_path, "w", encoding="utf-8").close()
    index = eve_event_index.build_index([eve_path], poll_s=0.005, max_events=128)
    eve_event_index.start(index)
    try:
        start_cursor = eve_event_index.cursor(index)
        event = {
            "event_type": "alert",
            "community_id": "1:test",
            "src_port": 41000,
            "dest_port": 80,
            "pathb_request_id": "rid-123",
            "alert": {"signature_id": 9100600, "action": "blocked", "signature": "test"},
            "verdict": {"action": "drop"},
        }
        with open(eve_path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(event) + "\n")
        combined = eve_correlator.alert_predicate_combined("1:test", 41000)
        predicate = eve_correlator.alert_predicate_flowbus("rid-123", combined)
        matched = eve_event_index.wait_for_policy_match(index, predicate, event_should_block, time.monotonic() + 1.0, start_cursor=start_cursor)
        if matched is None:
            raise AssertionError("event index did not return matching event")
        if matched.get("alert", {}).get("signature_id") != 9100600:
            raise AssertionError("unexpected event returned")
        print("PASS eve_event_index matched_sid=%s buffered=%d" % (matched.get("alert", {}).get("signature_id"), eve_event_index.cursor(index)))
    finally:
        eve_event_index.stop(index)


def event_should_block(event):
    alert = event.get("alert", {})
    verdict = event.get("verdict", {})
    return alert.get("action") == "blocked" or verdict.get("action") == "drop"


if __name__ == "__main__":
    main()
