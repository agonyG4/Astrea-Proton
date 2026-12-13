#!/usr/bin/env python3
"""Compare requested Wayland commit timestamps with presentation feedback.

One connection only. No Reflex IDs, CPU input timestamps or optical latency
can be inferred from this trace. Feedback is bound at wl_surface.commit.
"""
import argparse
from collections import Counter, defaultdict
import json
import re
import statistics

def stamp(hi, lo, ns):
    hi, lo, ns = map(int, (hi, lo, ns))
    if not (0 <= hi <= 0xffffffff and 0 <= lo <= 0xffffffff and 0 <= ns < 1000000000):
        raise ValueError("invalid timestamp")
    return ((hi << 32) | lo) * 1000000000 + ns

def analyze(lines):
    timers, targets, active = {}, {}, {}
    ambiguous = set()
    pending = defaultdict(list)
    clocks, counts, deltas = {}, Counter(), defaultdict(list)
    patterns = {
        "timer": r"->\s+wp_commit_timing_manager_v1#\d+\.get_timer\(new id wp_commit_timer_v1#(\d+), wl_surface#(\d+)\)",
        "target": r"->\s+wp_commit_timer_v1#(\d+)\.set_timestamp\((\d+), (\d+), (\d+)\)",
        "timer_destroy": r"->\s+wp_commit_timer_v1#(\d+)\.destroy\(",
        "clock": r"wp_presentation#(\d+)\.clock_id\((\d+)\)",
        "feedback": r"->\s+wp_presentation#(\d+)\.feedback\(wl_surface#(\d+), new id wp_presentation_feedback#(\d+)\)",
        "commit": r"->\s+wl_surface#(\d+)\.commit\(",
        "destroy": r"->\s+wl_surface#(\d+)\.destroy\(",
        "terminal": r"wp_presentation_feedback#(\d+)\.(presented|discarded)\(([^)]*)\)",
    }
    patterns = {k: re.compile(v) for k,v in patterns.items()}
    for line in lines:
        for kind, pattern in patterns.items():
            m = pattern.search(line)
            if m:
                break
        else:
            continue
        g = m.groups()
        if kind == "timer":
            timer, surface = g
            if timer in timers: counts["ambiguous_timer"] += 1
            timers[timer] = surface
        elif kind == "timer_destroy":
            timers.pop(g[0], None)
        elif kind == "target":
            timer, hi, lo, ns = g
            surface = timers.get(timer)
            if surface is None:
                counts["unknown_timer"] += 1
                continue
            if surface in targets:
                counts["duplicate_target"] += 1
                continue
            try:
                targets[surface] = stamp(hi, lo, ns)
            except ValueError:
                counts["malformed"] += 1
        elif kind == "clock":
            clocks[g[0]] = int(g[1])
        elif kind == "feedback":
            presentation, surface, feedback = g
            if feedback in active:
                counts["duplicate_feedback"] += 1
                ambiguous.add(feedback)
                continue
            active[feedback] = (surface, presentation, None, False)
            pending[surface].append(feedback)
        elif kind == "commit":
            surface = g[0]
            target = targets.pop(surface, None)
            if target is not None: counts["timed_commits"] += 1
            for fid in pending.pop(surface, []):
                s, p, _, _ = active[fid]
                active[fid] = (s, p, target, True)
        elif kind == "destroy":
            surface = g[0]
            targets.pop(surface, None)
            for fid in pending.pop(surface, []):
                active.pop(fid, None)
            timers = {k:v for k,v in timers.items() if v != surface}
        elif kind == "terminal":
            fid, result, args = g
            entry = active.pop(fid, None)
            if fid in ambiguous:
                ambiguous.remove(fid)
                counts["ambiguous_terminal_excluded"] += 1
                if entry is not None and not entry[3]:
                    pending[entry[0]].remove(fid)
                continue
            if entry is None:
                counts["unmatched_terminal"] += 1
                continue
            surface, presentation, target, committed = entry
            if not committed:
                counts["uncommitted_terminal"] += 1
                pending[surface].remove(fid)
                continue
            if target is None:
                counts["untimed_" + result] += 1
                continue
            counts["timed_" + result] += 1
            if result != "presented":
                continue
            if presentation not in clocks:
                counts["unknown_clock"] += 1
                continue
            try:
                parts = args.split(",")
                if len(parts) != 7: raise ValueError("bad event")
                actual = stamp(*parts[:3])
            except ValueError:
                counts["malformed"] += 1
                continue
            # Both protocol timestamps share the advertised presentation clock.
            delta = actual - target
            deltas[surface].append(delta)
            if delta < 0: counts["early_feedback"] += 1
    counts["pending_ambiguous_feedback"] = len(ambiguous)
    counts["pending_feedback"] = len(active)
    counts["pending_timed_feedback"] = sum(x[2] is not None for x in active.values())
    return {"counts": dict(counts), "clock_ids": sorted(set(clocks.values())),
            "target_error_ms_by_surface": {s: {"matched":len(v), "early":sum(x<0 for x in v),
                "min":min(v)/1e6, "median":statistics.median(v)/1e6,
                "max":max(v)/1e6} for s,v in deltas.items()}}

def self_test():
    lines = [
        "wp_presentation#2.clock_id(1)",
        "-> wp_commit_timing_manager_v1#4.get_timer(new id wp_commit_timer_v1#5, wl_surface#3)",
        "-> wp_presentation#2.feedback(wl_surface#3, new id wp_presentation_feedback#6)",
        "-> wp_commit_timer_v1#5.set_timestamp(0, 2, 1000000)",
        "-> wl_surface#3.commit()",
        "-> wl_surface#3.commit()",
        "wp_presentation_feedback#6.presented(0, 2, 1500000, 6060606, 0, 0, 1)",
        "-> wp_presentation#2.feedback(wl_surface#3, new id wp_presentation_feedback#6)",
        "-> wp_commit_timer_v1#5.set_timestamp(0, 3, 1000000)",
        "-> wl_surface#3.commit()",
        "wp_presentation_feedback#6.presented(0, 3, 500000, 6060606, 0, 0, 1)",
        "-> wp_presentation#2.feedback(wl_surface#3, new id wp_presentation_feedback#6)",
        "-> wl_surface#3.commit()",
        "wp_presentation_feedback#6.discarded()",
    ]
    x = analyze(lines)
    assert x["counts"]["early_feedback"] == 1
    assert x["counts"]["timed_commits"] == 2
    assert x["counts"]["untimed_discarded"] == 1
    assert x["target_error_ms_by_surface"]["3"]["median"] == 0
    assert x["counts"]["pending_feedback"] == 0
    print("Commit timing trace self-test passed")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("trace", nargs="?")
    p.add_argument("--self-test", action="store_true")
    a=p.parse_args()
    if a.self_test:
        self_test()
    else:
        if not a.trace: p.error("trace required")
        with open(a.trace, encoding="utf-8", errors="replace") as f:
            print(json.dumps(analyze(f), indent=2))

if __name__ == "__main__":
    main()
