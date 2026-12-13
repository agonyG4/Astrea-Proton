#!/usr/bin/env python3
"""Low-rate host telemetry; no injected code, root access or subprocess per sample."""
import argparse
import ctypes as C
import json
import os
from pathlib import Path
import platform
import signal
import sys
import time

PROC = Path("/proc")
SYS = Path("/sys")
PAGE = os.sysconf("SC_PAGE_SIZE")
HZ = os.sysconf("SC_CLK_TCK")
U = C.c_uint

class Memory(C.Structure):
    _fields_ = [(name, C.c_ulonglong) for name in ("total", "free", "used")]

class Utilization(C.Structure):
    _fields_ = [("gpu", U), ("memory", U)]

class Nvml:
    def __init__(self, index):
        self.lib = C.CDLL("libnvidia-ml.so.1")
        self.handle = C.c_void_p()
        self.bind("nvmlInit_v2", [])
        self.bind("nvmlShutdown", [])
        self.bind("nvmlDeviceGetHandleByIndex_v2", [U, C.POINTER(C.c_void_p)])
        if self.lib.nvmlInit_v2():
            raise RuntimeError("NVML init failed")
        try:
            if self.lib.nvmlDeviceGetHandleByIndex_v2(index, C.byref(self.handle)):
                raise RuntimeError("NVML device index unavailable")
            self.bind("nvmlDeviceGetMemoryInfo", [C.c_void_p, C.POINTER(Memory)])
            self.bind("nvmlDeviceGetUtilizationRates", [C.c_void_p, C.POINTER(Utilization)])
        except Exception:
            self.close()
            raise

    def bind(self, name, args):
        fn = getattr(self.lib, name)
        fn.argtypes = args
        fn.restype = C.c_int
        return fn

    def scalar(self, name, *args):
        try:
            fn = self.bind(name, [C.c_void_p] + [U] * len(args) + [C.POINTER(U)])
        except AttributeError:
            return None
        value = U()
        return value.value if fn(self.handle, *args, C.byref(value)) == 0 else None

    def sample(self):
        m, u = Memory(), Utilization()
        data = {}
        if self.lib.nvmlDeviceGetMemoryInfo(self.handle, C.byref(m)) == 0:
            data.update(vram_total_bytes=m.total, vram_used_bytes=m.used, vram_free_bytes=m.free)
        if self.lib.nvmlDeviceGetUtilizationRates(self.handle, C.byref(u)) == 0:
            data.update(gpu_busy_pct=u.gpu, memory_controller_busy_pct=u.memory)
        for key, name, args in (
            ("graphics_mhz", "nvmlDeviceGetClockInfo", (0,)),
            ("memory_mhz", "nvmlDeviceGetClockInfo", (2,)),
            ("temperature_c", "nvmlDeviceGetTemperature", (0,)),
            ("power_mw", "nvmlDeviceGetPowerUsage", ()),
            ("pcie_gen", "nvmlDeviceGetCurrPcieLinkGeneration", ()),
            ("pcie_width", "nvmlDeviceGetCurrPcieLinkWidth", ()),
            ("pcie_tx_kib_s", "nvmlDeviceGetPcieThroughput", (0,)),
            ("pcie_rx_kib_s", "nvmlDeviceGetPcieThroughput", (1,)),
        ):
            data[key] = self.scalar(name, *args)
        return data

    def close(self):
        self.lib.nvmlShutdown()

def integers(path):
    return [int(x) for x in path.read_text().split()]

def meminfo():
    wanted = {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"}
    result = {}
    for line in (PROC / "meminfo").read_text().splitlines():
        key, _, val = line.partition(":")
        if key in wanted:
            result[key + "_bytes"] = int(val.split()[0]) * 1024
    return result

def vmstat():
    wanted = {"pswpin", "pswpout", "pgmajfault"}
    return {k: int(v) for k, v in (line.split() for line in
            (PROC / "vmstat").read_text().splitlines()) if k in wanted}

def cpu_ticks():
    result = {}
    for line in (PROC / "stat").read_text().splitlines():
        parts = line.split()
        if not parts or not parts[0].startswith("cpu"):
            break
        values = [int(x) for x in parts[1:9]]
        if len(values) == 8:
            result[parts[0]] = (sum(values), values[3] + values[4])
    return result

def cpu_delta(old, new):
    result = {}
    for k, (total, idle) in new.items():
        if k in old:
            dt = total - old[k][0]
            di = idle - old[k][1]
            if dt > 0 and 0 <= di <= dt:
                result[k] = round(100 * (dt - di) / dt, 3)
    return result

def pressure():
    result = {}
    for resource in ("cpu", "memory", "io"):
        try:
            for line in (PROC / "pressure" / resource).read_text().splitlines():
                kind, *fields = line.split()
                total = next(int(x.split("=")[1]) for x in fields if x.startswith("total="))
                result[resource + "_" + kind + "_us"] = total
        except (OSError, StopIteration, ValueError):
            continue
    return result

def zram():
    result = {}
    for p in sorted((SYS / "block").glob("zram*/mm_stat")):
        try:
            orig, compressed, resident, *_ = integers(p)
            result[p.parent.name] = dict(original_bytes=orig, compressed_bytes=compressed,
                                         resident_bytes=resident)
        except (OSError, ValueError):
            continue
    return result

def process_stat(pid):
    try:
        s = (PROC / str(pid) / "stat").read_text()
        # comm may contain spaces and parentheses; split after its final ')'.
        a = s[s.rfind(")") + 2:].split()
        return dict(start_ticks=int(a[19]), cpu_ticks=int(a[11])+int(a[12]),
                    major_faults=int(a[9]), threads=int(a[17]),
                    rss_bytes=int(a[21])*PAGE)
    except (OSError, IndexError, ValueError):
        return None

def process_memory(pid):
    """Optional PSS/SwapPss; expensive page-table walk, not part of default sampling."""
    wanted = {"Pss", "Private_Clean", "Private_Dirty", "Swap", "SwapPss"}
    try:
        result = {}
        for line in (PROC / str(pid) / "smaps_rollup").read_text().splitlines():
            key, _, value = line.partition(":")
            if key in wanted:
                fields = value.split()
                if len(fields) == 2 and fields[1] == "kB":
                    result[key + "_bytes"] = int(fields[0]) * 1024
        return result or None
    except (OSError, ValueError):
        return None

def process_sched(pid):
    # These status counters belong to the thread-group leader, not all threads.
    fields = {"voluntary_ctxt_switches", "nonvoluntary_ctxt_switches", "Cpus_allowed_list"}
    try:
        result = {}
        for line in (PROC / str(pid) / "status").read_text().splitlines():
            key, _, value = line.partition(":")
            if key in fields:
                result[key] = value.strip() if key == "Cpus_allowed_list" else int(value)
        return result or None
    except (OSError, ValueError):
        return None

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--duration", type=float, default=60)
    p.add_argument("--interval", type=float, default=1)
    p.add_argument("--pid", type=int, action="append", default=[])
    p.add_argument("--pss", action="store_true", help="opt-in smaps_rollup sampling for explicit PIDs")
    p.add_argument("--sched", action="store_true", help="sample leader affinity and context-switch counts")
    p.add_argument("--gpu", type=int, default=0)
    p.add_argument("--label", default="unlabeled")
    args = p.parse_args()
    import math
    if not math.isfinite(args.duration) or not math.isfinite(args.interval) or not (
        0.25 <= args.interval <= 60 and args.interval <= args.duration <= 86400
    ) or args.gpu < 0 or any(pid <= 0 for pid in args.pid):
        p.error("interval 0.25–60 s, duration >= interval and <= 86400 s, positive PIDs and GPU index >= 0")
    stop = False
    def request_stop(*_):
        nonlocal stop
        stop = True
    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    # Exclusive creation prevents accidental overwrite of benchmark data.
    with args.output.open("x", encoding="utf-8", buffering=1) as f:
        gpu = None
        try:
            gpu = Nvml(args.gpu)
        except (OSError, AttributeError, RuntimeError) as exc:
            print("NVML unavailable:", exc, file=sys.stderr)
        try:
            before = time.monotonic_ns()
            wall_start = time.time_ns()
            after = time.monotonic_ns()
            monotonic_start = (before + after) // 2
            t0 = monotonic_start / 1e9
            cpu0 = time.process_time()
            def emit(record):
                f.write(json.dumps(record, separators=(",", ":"), allow_nan=False) + "\n")
            emit(dict(type="metadata", schema=1, label=args.label, interval_s=args.interval,
                      duration_s=args.duration, wall_start_ns=wall_start,
                      monotonic_start_ns=monotonic_start, clock_pair_span_ns=after-before,
                      kernel=platform.release(), logical_cpus=os.cpu_count(),
                      page_bytes=PAGE, clock_ticks_per_s=HZ,
                      gpu_index=args.gpu, nvml_available=gpu is not None,
                      pss_enabled=args.pss, sched_enabled=args.sched, pids=sorted(set(args.pid))))
            old_cpu = cpu_ticks()
            old_proc = {pid: process_stat(pid) for pid in set(args.pid)}
            old_t = t0
            deadline = t0 + args.interval
            samples = 0
            skipped = 0
            while not stop and deadline <= t0 + args.duration + 1e-9:
                time.sleep(max(0, deadline - time.monotonic()))
                if stop:
                    break
                t = time.monotonic()
                current = cpu_ticks()
                procs = {}
                for pid, prev in old_proc.items():
                    now = process_stat(pid) if prev is not None else None
                    if now and prev and now["start_ticks"] != prev["start_ticks"]:
                        # Never attribute recycled PIDs to the previous process.
                        now = None
                    if now and prev and t > old_t:
                        delta = now["cpu_ticks"] - prev["cpu_ticks"]
                        if delta >= 0:
                            now["cpu_pct_one_core"] = round(100*delta/HZ/(t-old_t), 3)
                    if now and args.pss:
                        memory = process_memory(pid)
                        identity = process_stat(pid)
                        if not identity or identity["start_ticks"] != now["start_ticks"]:
                            now = None
                        else:
                            now["memory_detail"] = memory
                    if now and args.sched:
                        sched = process_sched(pid)
                        identity = process_stat(pid)
                        if not identity or identity["start_ticks"] != now["start_ticks"]:
                            now = None
                        else:
                            now["leader_sched"] = sched
                    procs[str(pid)] = now
                    # A disappeared process is not silently reattached.
                    old_proc[pid] = now if prev is not None else None
                emit(dict(type="sample", elapsed_s=round(t-t0, 6), dt_s=round(t-old_t, 6),
                          cpu_busy_pct=cpu_delta(old_cpu, current), memory=meminfo(),
                          vmstat=vmstat(), pressure=pressure(), zram=zram(),
                          gpu=gpu.sample() if gpu else None, processes=procs))
                old_cpu, old_t = current, t
                samples += 1
                deadline += args.interval
                now = time.monotonic()
                if deadline <= now:
                    missed = int((now-deadline)/args.interval)+1
                    skipped += missed
                    deadline += missed*args.interval
            emit(dict(type="summary", samples=samples, skipped_intervals=skipped,
                      elapsed_s=round(time.monotonic()-t0, 6),
                      collector_cpu_s=round(time.process_time()-cpu0, 6),
                      interrupted=stop))
        finally:
            if gpu:
                gpu.close()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
