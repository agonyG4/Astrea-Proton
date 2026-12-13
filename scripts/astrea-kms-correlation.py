#!/usr/bin/env python3
"""Compare presentation timestamps with a simultaneous Typhon KMS trace."""
import argparse
import bisect
import collections
import json
import re
import statistics

PRESENTED = re.compile(r'wp_presentation_feedback#\d+\.presented\(([^)]*)\)')

def correlate(wsi, kms, tolerance_ns=1000):
    # KMS records use CLOCK_MONOTONIC. Caller must verify the WSI clock
    # announcement matches, and capture the same session/output.
    flips = sorted(r['timestamp_ns'] for r in kms
                   if r.get('event') == 'pageflip_presented'
                   and r.get('timestamp_clock') == 'CLOCK_MONOTONIC')
    if not flips:
        raise ValueError('no monotonic pageflip records')
    errors = []
    sequences = collections.Counter()
    flags = collections.Counter()
    matched_indices = set()
    for line in wsi:
        event = PRESENTED.search(line)
        if not event:
            continue
        hi, lo, ns, refresh, sh, sl, flag = map(int, event[1].split(','))
        if not 0 <= ns < 1000000000:
            raise ValueError('invalid presentation timestamp')
        t = ((hi << 32) | lo) * 1000000000 + ns
        i = bisect.bisect_left(flips, t)
        idx = min(range(max(0, i-1), min(len(flips), i+1)),
                  key=lambda j: abs(t-flips[j]))
        delta = abs(t-flips[idx])
        errors.append(delta)
        if delta <= tolerance_ns:
            matched_indices.add(idx)
        sequences[str((sh << 32) | sl)] += 1
        flags[str(flag)] += 1
    if not errors:
        raise ValueError('no presented feedback records')
    return {
        'pageflip_records': len(flips),
        'feedbacks': len(errors),
        'within_tolerance': sum(e <= tolerance_ns for e in errors),
        'distinct_matched_pageflips': len(matched_indices),
        'tolerance_ns': tolerance_ns,
        'median_difference_ns': statistics.median(errors),
        'max_difference_ns': max(errors),
        'zero_sequence_feedbacks': sequences['0'],
        'flags_raw': dict(flags),
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wsi')
    parser.add_argument('kms')
    parser.add_argument('--tolerance-ns', type=int, default=1000)
    args = parser.parse_args()
    if args.tolerance_ns < 0:
        parser.error('tolerance must be nonnegative')
    with open(args.wsi, encoding='utf-8', errors='replace') as wsi, open(args.kms, encoding='utf-8') as kms:
        lines = list(wsi)
        clocks = {int(v) for line in lines for v in re.findall(r'wp_presentation#\d+\.clock_id\((\d+)\)', line)}
        if clocks != {1}: # Linux CLOCK_MONOTONIC
            parser.error(f'expected CLOCK_MONOTONIC announcement, observed {clocks}')
        result = correlate(lines, map(json.loads, kms), args.tolerance_ns)
    print(json.dumps(result, indent=2))
    return int(result['within_tolerance'] != result['feedbacks'])

if __name__ == '__main__':
    raise SystemExit(main())
