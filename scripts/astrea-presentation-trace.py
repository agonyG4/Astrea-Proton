#!/usr/bin/env python3
"""Analyze presentation feedback lifetimes in a single Wayland connection trace."""
import argparse
import collections
import json
import re
import statistics

REQUEST = re.compile(r'->\s+wp_presentation#\d+\.feedback\(wl_surface#(\d+),\s*new id wp_presentation_feedback#(\d+)\)')
EVENT = re.compile(r'wp_presentation_feedback#(\d+)\.(presented|discarded)\(([^)]*)\)')

def analyze(lines):
    active = {}
    per_surface = {}
    counts = collections.Counter()
    flags = collections.Counter()
    for line in lines:
        request = REQUEST.search(line)
        if request:
            surface, feedback = map(int, request.groups())
            counts['requests'] += 1
            if feedback in active:
                counts['duplicate_active_ids'] += 1
                continue
            active[feedback] = surface
            continue
        event = EVENT.search(line)
        if not event:
            continue
        feedback, kind, args = event.groups()
        feedback = int(feedback)
        counts[kind] += 1
        if feedback not in active:
            counts['unmatched_terminal_events'] += 1
            continue
        surface = active.pop(feedback)
        if kind == 'discarded':
            continue
        try:
            hi, lo, ns, refresh, seq_hi, seq_lo, flag = (int(x.strip(), 0) for x in args.split(','))
            if not all(0 <= v <= 0xffffffff for v in (hi, lo, refresh, seq_hi, seq_lo, flag)) or not 0 <= ns < 1000000000:
                raise ValueError('out of range')
        except ValueError:
            counts['malformed_presented'] += 1
            continue
        stamp = ((hi << 32) | lo) * 1000000000 + ns
        seq = (seq_hi << 32) | seq_lo
        data = per_surface.setdefault(surface, {'timestamps': [], 'refresh': [], 'sequences': []})
        data['timestamps'].append(stamp)
        data['refresh'].append(refresh)
        data['sequences'].append(seq)
        flags[str(flag)] += 1
    surfaces = {}
    for surface, data in per_surface.items():
        stamps = data['timestamps']
        intervals = [(b-a)/1000000 for a,b in zip(stamps, stamps[1:])]
        surfaces[str(surface)] = {
            'presented': len(stamps),
            'nonincreasing_timestamp_intervals': sum(v <= 0 for v in intervals),
            'median_event_order_interval_ms': statistics.median(intervals) if intervals else None,
            'max_event_order_interval_ms': max(intervals) if intervals else None,
            'refresh_ns_values': sorted(set(data['refresh'])),
            'zero_sequence_events': data['sequences'].count(0),
        }
    return {
        **{k: counts[k] for k in ('requests','presented','discarded','duplicate_active_ids','unmatched_terminal_events','malformed_presented')},
        'pending_at_trace_end': len(active),
        'pending_by_surface': dict(collections.Counter(active.values())),
        'flags_raw': dict(flags),
        'surfaces': surfaces,
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', help='One connection only; combined multi-process Wine logs may reuse IDs independently.')
    args = parser.parse_args()
    with open(args.trace, encoding='utf-8', errors='replace') as stream:
        result = analyze(stream)
    print(json.dumps(result, indent=2))
    return int(any(result[k] for k in ('duplicate_active_ids','unmatched_terminal_events','malformed_presented')))

if __name__ == '__main__':
    raise SystemExit(main())
