#!/usr/bin/env python3
"""Summarize a WAYLAND_DEBUG=client trace without changing the running session."""
import argparse
import json
import re

PATTERNS = {
    "sync_surfaces": r"wp_linux_drm_syncobj_manager_v1#\d+\.get_surface\(",
    "timeline_imports": r"wp_linux_drm_syncobj_manager_v1#\d+\.import_timeline\(",
    "acquire_points": r"wp_linux_drm_syncobj_surface_v1#\d+\.set_acquire_point\(",
    "release_points": r"wp_linux_drm_syncobj_surface_v1#\d+\.set_release_point\(",
    "feedback_requests": r"wp_presentation#\d+\.feedback\(",
    "presented": r"wp_presentation_feedback#\d+\.presented\(",
    "discarded": r"wp_presentation_feedback#\d+\.discarded\(",
    "fifo_set": r"wp_fifo_v1#\d+\.set_barrier\(",
    "fifo_wait": r"wp_fifo_v1#\d+\.wait_barrier\(",
    "commit_timestamps": r"wp_commit_timer_v1#\d+\.set_timestamp\(",
    "surface_commits": r"wl_surface#\d+\.commit\(",
    "protocol_errors": r"wl_display#\d+\.error\(",
}

def summarize(lines):
    patterns = {k: re.compile(v) for k, v in PATTERNS.items()}
    counts = dict.fromkeys(patterns, 0)
    for line in lines:
        for key, pattern in patterns.items():
            counts[key] += len(pattern.findall(line))
    return counts

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace")
    args = parser.parse_args()
    with open(args.trace, encoding="utf-8", errors="replace") as stream:
        counts = summarize(stream)
    print(json.dumps(counts, indent=2))
    # Counts describe requests/events, not fence completion or frame correctness.
    return int(bool(counts["protocol_errors"]))

if __name__ == "__main__":
    raise SystemExit(main())
