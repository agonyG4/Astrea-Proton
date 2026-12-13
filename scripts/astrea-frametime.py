#!/usr/bin/env python3
"""Analyze per-present MangoHud CSV logs; compare independent repeat runs."""
import argparse
import csv
import json
import math
from pathlib import Path
import statistics as st
import sys

def percentile(sorted_values, p):
    """Linear interpolation, Hyndman-Fan type 7."""
    i = (len(sorted_values) - 1) * p / 100
    lo = math.floor(i)
    hi = math.ceil(i)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (i - lo)

def read_log(path):
    frames = []
    header = None
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        for number, row in enumerate(csv.reader(f), 1):
            if not row or not any(v.strip() for v in row):
                continue
            if header is None:
                names = [x.strip().lower() for x in row]
                if "frametime" in names and "elapsed" in names:
                    if len(set(names)) != len(names):
                        raise ValueError(f"{path}:{number}: duplicate column names")
                    header = names
                continue
            if len(row) != len(header):
                raise ValueError(f"{path}:{number}: incomplete or incompatible row")
            try:
                ms = float(row[header.index("frametime")])
                ns = int(row[header.index("elapsed")])
            except ValueError as exc:
                raise ValueError(f"{path}:{number}: invalid timing value") from exc
            if not math.isfinite(ms) or ms <= 0 or ns < 0:
                raise ValueError(f"{path}:{number}: nonpositive/nonfinite frame or negative timestamp")
            if frames and ns <= frames[-1][0]:
                raise ValueError(f"{path}:{number}: timestamps not strictly increasing")
            frames.append((ns, ms))
    if header is None or len(frames) < 2:
        raise ValueError(f"{path}: no usable frame log")
    return frames

def analyze(frames, trim_start=0, trim_end=0, min_frames=1000):
    # Require contiguous frames after explicit edge trimming.
    low = frames[0][0] + trim_start * 1e9
    high = frames[-1][0] - trim_end * 1e9
    frames = [(ns, ms) for ns, ms in frames if low <= ns <= high]
    if len(frames) < min_frames or len(frames) < 2:
        raise ValueError(f"only {len(frames)} frames after trim; require {min_frames}")
    times = [ms for _, ms in frames]
    # Elapsed gaps correspond to the subsequent frame, not the first row.
    wall_ms = (frames[-1][0] - frames[0][0]) / 1e6
    frame_ms = math.fsum(times[1:])
    ratio = frame_ms / wall_ms
    # This catches many interval logs and dropped/duplicated frames, but cannot
    # prove log_interval=0. The caller must attest the capture mode.
    if not 0.90 <= ratio <= 1.10:
        raise ValueError(f"frame-time sum / timestamp span = {ratio:.3f}; not a reliable per-frame capture")
    ordered = sorted(times)
    n = len(times)
    total = math.fsum(times)
    med = percentile(ordered, 50)
    # Explicit fixed and relative thresholds; counts are not a diagnosis.
    relative = max(33.333333, 2 * med)
    def slowest_mean_fps(fraction):
        k = max(1, math.ceil(n*fraction))
        return 1000*k/math.fsum(ordered[-k:])
    return {
        "frames": n, "elapsed_s": wall_ms/1000,
        "frametime_sum_s": total/1000, "cadence_ratio": ratio,
        "avg_fps": 1000*n/total,
        "mean_ms": total/n, "median_ms": med,
        "p95_ms": percentile(ordered, 95), "p99_ms": percentile(ordered, 99),
        "p99_9_ms": percentile(ordered, 99.9),
        "max_ms": ordered[-1],
        "low_1pct_fps": slowest_mean_fps(.01),
        "low_0_1pct_fps": slowest_mean_fps(.001),
        "stutter_relative_threshold_ms": relative,
        "frames_over_relative_threshold": sum(x > relative for x in times),
        "frames_over_50ms": sum(x > 50 for x in times),
        "frames_over_100ms": sum(x > 100 for x in times),
        "tail_0_1pct_frames": math.ceil(n*.001),
        "warnings": (["fewer than 10 frames in slowest 0.1%; tail estimate unstable"]
                     if math.ceil(n*.001)<10 else []),
    }

METRICS = ("avg_fps", "median_ms", "p95_ms", "p99_ms", "p99_9_ms",
           "low_1pct_fps", "low_0_1pct_fps")

def summarize(runs):
    return {k: {"median": st.median(r[k] for r in runs),
                "min": min(r[k] for r in runs), "max": max(r[k] for r in runs)}
            for k in METRICS}

def compare(baseline, candidate):
    a, b = summarize(baseline), summarize(candidate)
    return {k: {"baseline": a[k], "candidate": b[k],
                "delta_pct": 100*(b[k]["median"]/a[k]["median"]-1),
                "ranges_overlap": max(a[k]["min"],b[k]["min"]) <= min(a[k]["max"],b[k]["max"]),
                "higher_is_better": k.endswith("fps")}
            for k in METRICS}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline", type=Path, nargs="+", required=True)
    p.add_argument("--candidate", type=Path, nargs="+")
    p.add_argument("--per-frame", action="store_true",
                   help="confirm MangoHud log_interval=0 for every input")
    p.add_argument("--trim-start", type=float, default=0)
    p.add_argument("--trim-end", type=float, default=0)
    p.add_argument("--min-frames", type=int, default=1000)
    p.add_argument("--output", type=Path, help="optional exclusive-create JSON report")
    args = p.parse_args()
    if not args.per_frame:
        p.error("explicit --per-frame confirmation required; interval logs are not valid")
    if not all(math.isfinite(x) and x >= 0 for x in (args.trim_start,args.trim_end)) or args.min_frames < 2:
        p.error("invalid trimming or frame count")
    paths = args.baseline + (args.candidate or [])
    if len({x.resolve() for x in paths}) != len(paths):
        p.error("each input must be a distinct capture")
    try:
        def load(files):
            return [{"path": str(path), **analyze(read_log(path),args.trim_start,args.trim_end,args.min_frames)}
                    for path in files]
        a = load(args.baseline)
        b = load(args.candidate) if args.candidate else []
        result = {"schema": 1, "per_frame_confirmed": True,
                  "trim_start_s": args.trim_start, "trim_end_s": args.trim_end,
                  "baseline_runs": a, "baseline_summary": summarize(a)}
        if b:
            result.update(candidate_runs=b,candidate_summary=summarize(b),comparison=compare(a,b))
            result["comparison_warnings"] = (
                ["fewer than three runs per group; exploratory only"] if min(len(a),len(b))<3 else [])
            result["comparison_warnings"].append(
                "range overlap is descriptive, not a significance test; verify identical workload and image quality")
        text=json.dumps(result,indent=2,allow_nan=False)
        if args.output:
            with args.output.open("x",encoding="utf-8") as f:
                f.write(text+"\n")
        print(text)
    except (OSError, ValueError) as exc:
        p.exit(2, f"astrea-frametime: {exc}\n")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
