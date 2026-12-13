#!/usr/bin/env python3
"""Summarize benchmark evidence, not automatic causal diagnoses."""
import argparse
import bisect
import importlib.util
import json
import math
from pathlib import Path
import re
import statistics

MARKER = re.compile(r"\b(ASTREA_(?:DXVK|VKD3D)(?:_MEMORY)?_V1)\s+")
MIB = 1024**2

def load_frames_module():
    spec = importlib.util.spec_from_file_location("frametime", Path(__file__).with_name("astrea-frametime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def number(value):
    if type(value) is int:
        return True
    return type(value) is float and math.isfinite(value)

def ratio(a,b):
    return a/b if number(a) and number(b) and a >= 0 and b > 0 else None

def delta(a,b):
    return b-a if number(a) and number(b) and b >= a >= 0 else None

def read_host(path):
    records = []
    with Path(path).open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("host record must be an object")
                records.append(row)
    if not records or records[0].get("type") != "metadata" or records[0].get("schema") != 1:
        raise ValueError("unsupported host telemetry metadata")
    if records[-1].get("type") != "summary":
        raise ValueError("incomplete host capture: missing final summary")
    samples = records[1:-1]
    summary = records[-1]
    if any(x.get("type") != "sample" for x in samples):
        raise ValueError("unexpected host record order")
    if type(summary.get("samples")) is not int or summary["samples"] != len(samples):
        raise ValueError("host summary sample count mismatch")
    if not samples:
        raise ValueError("no host samples")
    previous = 0
    for row in samples:
        t, dt = row.get("elapsed_s"), row.get("dt_s")
        if not number(t) or not number(dt) or t <= previous or dt <= 0 or abs(t-previous-dt)>0.01:
            raise ValueError("invalid host sampling cadence")
        for key in ("gpu", "cpu_busy_pct", "memory", "pressure", "vmstat", "processes", "zram"):
            if row.get(key) is not None and not isinstance(row[key], dict):
                raise ValueError("invalid host field: " + key)
        previous = t
    elapsed = summary.get("elapsed_s")
    if not number(elapsed) or elapsed < previous:
        raise ValueError("invalid host summary elapsed time")
    skipped = summary.get("skipped_intervals")
    if type(skipped) is not int or skipped < 0 or type(summary.get("interrupted")) is not bool:
        raise ValueError("invalid host summary status")
    meta = dict(records[0], capture_summary=summary)
    return meta, samples

def percent(value):
    return value if number(value) and 0 <= value <= 100 else None

def bounded_fraction(value):
    return value if value is not None and 0 <= value <= 1 else None


def host_windows(meta,samples,frames=None,offset=None):
    if frames is not None and not number(offset):
        raise ValueError("explicit frame clock offset required")
    times = [ns/1e9+offset for ns,_ in frames] if frames else []
    threshold = max(33.333333,2*statistics.median(ms for _,ms in frames)) if frames else None
    previous = None
    windows = []
    for s in samples:
        t, dt = s["elapsed_s"], s["dt_s"]
        g, mem, cpus = s.get("gpu") or {},s.get("memory") or {},s.get("cpu_busy_pct") or {}
        gpu = percent(g.get("gpu_busy_pct"))
        cores = [v for k,v in cpus.items() if k.startswith("cpu") and k[3:].isdigit() and percent(v) is not None]
        core = max(cores,default=None)
        vram = bounded_fraction(ratio(g.get("vram_used_bytes"),g.get("vram_total_bytes")))
        ram = bounded_fraction(ratio(mem.get("MemAvailable_bytes"),mem.get("MemTotal_bytes")))
        stalls = None
        swap = None
        if previous:
            p0,p1 = previous.get("pressure") or {},s.get("pressure") or {}
            d = delta(p0.get("memory_some_us"),p1.get("memory_some_us"))
            stalls = bounded_fraction(d/(dt*1e6)) if d is not None else None
            v0,v1 = previous.get("vmstat") or {},s.get("vmstat") or {}
            d = delta(v0.get("pswpin"),v1.get("pswpin"))
            page = meta.get("page_bytes")
            swap = d*page/dt/MIB if d is not None and number(page) and page>0 else None
        flags = []
        if number(gpu) and gpu>=95:
            flags.append("gpu_saturation")
        if number(gpu) and gpu<90 and core is not None and core>=90:
            flags.append("possible_cpu_limit")
        if vram is not None and vram>=.95:
            flags.append("high_global_vram")
        if ram is not None and ram<.10:
            flags.append("low_available_ram")
        if stalls is not None and stalls>=.05:
            flags.append("memory_stalls")
        if swap is not None and swap>=1:
            flags.append("swap_in_activity")
        # No extrapolation outside the captured frame interval.
        # Assign frame END timestamps to half-open (previous, current] windows.
        f = None
        if times and t-dt>=times[0] and t<=times[-1]:
            left=bisect.bisect_right(times,t-dt)
            right=bisect.bisect_right(times,t)
            ms=[v for _,v in frames[left:right]]
            f=dict(frames=len(ms),slow_frames=sum(x>threshold for x in ms),max_ms=max(ms,default=None))
        windows.append(dict(end_s=t,dt_s=dt,gpu_busy_pct=gpu,max_logical_cpu_pct=core,
                            global_vram_fraction=vram,available_ram_fraction=ram,
                            memory_stall_fraction=stalls,swap_in_mib_s=swap,
                            pcie_tx_kib_s=g.get("pcie_tx_kib_s"),pcie_rx_kib_s=g.get("pcie_rx_kib_s"),
                            flags=flags,frame_window=f))
        previous=s
    return windows

def evidence(windows):
    # Durations for sampled signals, not a percentage of hardware limit.
    covered=[w for w in windows if w["frame_window"] is not None]
    slow=[w for w in covered if w["frame_window"]["slow_frames"]>0]
    requirements = {
        "gpu_saturation": ("gpu_busy_pct",),
        "possible_cpu_limit": ("gpu_busy_pct", "max_logical_cpu_pct"),
        "high_global_vram": ("global_vram_fraction",),
        "low_available_ram": ("available_ram_fraction",),
        "memory_stalls": ("memory_stall_fraction",),
        "swap_in_activity": ("swap_in_mib_s",),
    }
    signals = {}
    for name, fields in requirements.items():
        known = [w for w in windows if all(w.get(f) is not None for f in fields)]
        observed = [w for w in known if name in w["flags"]]
        signals[name] = {
            "valid_windows": len(known),
            "unknown_windows": len(windows)-len(known),
            "observed_windows": len(observed),
            "observed_seconds": sum(w["dt_s"] for w in observed) if known else None,
            "slow_windows_with_signal": sum(name in w["flags"] for w in slow),
            "other_aligned_windows_with_signal": sum(name in w["flags"] for w in covered
                                                      if not w["frame_window"]["slow_frames"]),
        }
    return {"host_windows":len(windows),"aligned_windows":len(covered),
            "slow_frame_windows":len(slow),
            "empty_aligned_windows":sum(w["frame_window"]["frames"]==0 for w in covered),
            "signals":signals}

def read_internal(path):
    groups={}
    malformed=0
    with Path(path).open(encoding="utf-8",errors="replace") as stream:
        for line in stream:
            m=MARKER.search(line)
            if not m:continue
            try:
                row,_=json.JSONDecoder().raw_decode(line[m.end():])
                kind=m[1]
                dx=kind.startswith("ASTREA_DXVK")
                identity=(row["device"],) if dx else (row["tid"],row["start_ns"])
                clock="steady_us" if dx else "steady_ns"
                key=(kind,*identity)
                if "_MEMORY_" in kind:
                    heap=row["heap"]
                    if type(heap) is not int or not 0<=heap<16:
                        raise ValueError("invalid heap index")
                    key+=(heap,)
                if not all(type(v) is int and v>=0 for v in (*identity,row[clock])):
                    raise ValueError("invalid identity/time")
                groups.setdefault(key,[]).append(row)
            except (ValueError,KeyError,TypeError):
                malformed+=1
    result=[]
    for key,rows in sorted(groups.items()):
        kind=key[0]
        dx=kind.startswith("ASTREA_DXVK")
        clock="steady_us" if dx else "steady_ns"
        rows.sort(key=lambda r:r[clock])
        summary={"stream":list(key),"samples":len(rows)}
        if "_MEMORY_" in kind:
            valid=[ratio(r.get("driver_usage_bytes"),r.get("budget_bytes")) for r in rows
                   if r.get("budget_valid") is True and isinstance(r.get("flags"),int) and r["flags"]&1]
            valid=[x for x in valid if x is not None]
            summary.update(device_local_budget_samples=len(valid),
                           peak_usage_budget_ratio=max(valid,default=None),
                           samples_at_or_above_budget=sum(x>=1 for x in valid))
        else:
            keys=("presents","submits","cs_sync_us","gpu_sync_us","desc_copy_us","pipe_done") if dx else (
                 "jobs","command_buffers","execute_ns","wait_ns","signal_ns","sparse_ns","callback_ns")
            duration=sum(max(0,b[clock]-a[clock]) for a,b in zip(rows,rows[1:]))/(1e6 if dx else 1e9)
            summary["observed_span_s"]=duration
            summary["counter_deltas"]={}
            for k in keys:
                pairs=[delta(a.get(k),b.get(k)) if b[clock]>a[clock] else None for a,b in zip(rows,rows[1:])]
                summary["counter_deltas"][k]={"sum":sum(v for v in pairs if v is not None) if any(v is not None for v in pairs) else None,
                    "valid_intervals":sum(v is not None for v in pairs),"unknown_or_reset_intervals":sum(v is None for v in pairs)}
            if not dx:
                summary["peak_pending"]=max((r["peak_pending"] for r in rows if number(r.get("peak_pending"))),default=None)
        result.append(summary)
    return {"path":str(path),"malformed_records":malformed,"streams":result}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host",required=True,type=Path)
    p.add_argument("--frames",type=Path)
    p.add_argument("--per-frame",action="store_true")
    p.add_argument("--frame-offset-s",type=float,help="host elapsed time corresponding to MangoHud elapsed zero")
    p.add_argument("--internal",type=Path,nargs="*",default=[])
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    try:
        meta,samples=read_host(args.host)
        frames=None
        if args.frames:
            if not args.per_frame or not number(args.frame_offset_s):
                raise ValueError("frames require --per-frame and explicit --frame-offset-s")
            ft=load_frames_module()
            frames=ft.read_log(args.frames)
            ft.analyze(frames)
        windows=host_windows(meta,samples,frames,args.frame_offset_s)
        report={"schema":1,"label":meta.get("label"),"frame_offset_s":args.frame_offset_s,
                "capture_summary":meta["capture_summary"],
                "evidence":evidence(windows),"windows":windows,
                "internal":[read_internal(x) for x in args.internal],
                "limitations":["heuristic indicators, not causal diagnosis or proof of game bottleneck",
                 "host activity includes other processes; frame cap/vsync may reduce GPU utilization",
                 "NVML global VRAM is not process residency; PCIe throughput alone does not prove paging",
                 "memory PSI and swap activity are system-wide; first interval has no prior cumulative sample",
                 "internal log clock epochs are independent; report streams separately without cross-clock alignment",
                 "co-occurrence in sample windows is not causation; no data is not evidence of absence"]}
        text=json.dumps(report,indent=2,allow_nan=False)
        if args.output:
            with args.output.open("x",encoding="utf-8") as f:f.write(text+"\n")
        print(text)
    except (OSError,ValueError,TypeError,KeyError) as exc:
        p.exit(2,f"astrea-bottlenecks: {exc}\n")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
