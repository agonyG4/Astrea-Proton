#!/usr/bin/env python3
"""Correlate FIFO barrier lifetimes by surface generation and commit sequence."""
import argparse
from collections import Counter
import json
import re
import statistics

TERMINAL = {
    "FifoBarrierPresented": "presented",
    "FifoBarrierFallback": "fallback",
    "FifoBarrierTeardown": "teardown",
}
FIELDS = re.compile(r"\b(event|surface_id|surface_generation|commit_sequence|monotonic_ns|timestamp_ns)=(\S+)")

def summarize(lines, surface=None):
    active = {}
    settled = set()
    counts = Counter()
    ages = {reason: [] for reason in TERMINAL.values()}
    for line in lines:
        f = dict(FIELDS.findall(line))
        event = f.get("event")
        if event != "FifoBarrierSet" and event not in TERMINAL:
            continue
        if surface is not None and f.get("surface_id") != str(surface):
            continue
        if not all(f.get(k) for k in ("surface_id", "surface_generation", "commit_sequence")):
            counts["malformed"] += 1
            continue
        key = (f["surface_id"], f["surface_generation"], f["commit_sequence"])
        if f["surface_generation"] == "None":
            counts["unknown_generation"] += 1
            continue
        clock = "monotonic_ns" if "monotonic_ns" in f else "timestamp_ns"
        try:
            stamp = int(f[clock])
        except (KeyError, ValueError):
            counts["malformed"] += 1
            continue
        if event == "FifoBarrierSet":
            counts["set"] += 1
            if key in active or key in settled:
                counts["duplicate_set"] += 1
                continue
            active[key] = (clock, stamp)
            continue
        counts[TERMINAL[event]] += 1
        if key in settled:
            counts["duplicate_terminal"] += 1
            continue
        settled.add(key)
        start = active.pop(key, None)
        if start is None:
            counts["unmatched_terminal"] += 1
            continue
        if start[0] != clock or stamp < start[1]:
            counts["invalid_interval"] += 1
            continue
        ages[TERMINAL[event]].append((stamp - start[1]) / 1e6)
    counts["unmatched_set"] = len(active)
    return {"counts": dict(counts), "terminal_events_observed": any(counts[r] for r in TERMINAL.values()),
            "matched_age_ms": {r: {"count": len(v), "median": statistics.median(v) if v else None,
                                   "max": max(v) if v else None} for r, v in ages.items()}}

def self_test():
    def line(event, seq, time, generation=2):
        return f"event={event} surface_id=7 surface_generation=Some({generation}) commit_sequence={seq} monotonic_ns={time}"
    rows = [line("FifoBarrierSet", 1, 100), line("FifoBarrierPresented", 1, 6100100),
            line("FifoBarrierSet", 2, 200), line("FifoBarrierFallback", 2, 34000200),
            line("FifoBarrierSet", 3, 300), line("FifoBarrierTeardown", 3, 400),
            line("FifoBarrierPresented", 1, 7100100), line("FifoBarrierPresented", 9, 100),
            line("FifoBarrierSet", 4, 500), line("FifoBarrierPresented", 4, 600, 3)]
    x = summarize(rows, 7)
    assert x["counts"]["duplicate_terminal"] == 1
    assert x["counts"]["unmatched_terminal"] == 2
    assert x["counts"]["unmatched_set"] == 1
    assert x["matched_age_ms"]["presented"]["median"] == 6.1
    assert x["matched_age_ms"]["fallback"]["median"] == 34
    assert not summarize([rows[0]])["terminal_events_observed"]
    print("FIFO trace self-test passed")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("trace", nargs="?")
    p.add_argument("--surface", type=int)
    p.add_argument("--self-test", action="store_true")
    a = p.parse_args()
    if a.self_test:
        self_test()
        return
    if not a.trace:
        p.error("trace required")
    with open(a.trace, encoding="utf-8", errors="replace") as f:
        print(json.dumps(summarize(f, a.surface), indent=2))

if __name__ == "__main__":
    main()
