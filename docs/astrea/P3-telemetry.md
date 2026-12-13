# P3.1 — Host telemetry foundation

scripts/astrea-telemetry.py collects line-delimited JSON using monotonic timestamps, one-second default sampling, /proc/stat per-logical-CPU deltas, memory availability, swap counters, major page faults, PSI cumulative stall times, zram physical/logical usage, explicit process PID CPU/RSS/thread counts and direct NVML GPU counters. NVML is optional and errors become missing fields, not fabricated zero values. No third-party Python dependency, root access, driver changes, game injection or nvidia-smi subprocess per sample. GPU memory is device-wide physical allocation, not Vulkan budget or per-game residency. GPU utilization is an NVML sampling-window measurement; PCIe counters are short-window estimates. Host CPU percentage excludes idle and iowait; process CPU is normalized to one logical CPU (can exceed 100%). PSI/vmstat are cumulative; derive rates from elapsed time. RSS includes shared pages; do not sum RSS and call it unique memory. Explicit PIDs do not automatically include child processes.

Usage (from the repository after integration):
    scripts/astrea-telemetry.py --output run01.jsonl --duration 60 --interval 1 --pid GAME_PID --label warm-baseline

The output must not exist. A metadata record, sample records and a final summary include actual elapsed times, skipped intervals and collector CPU time. A 3-second live smoke test on Kaiser verified NVML 8 GiB total, CPU deltas, PID identity and valid JSON. This was during compilation, not a game benchmark. Do not use those samples as the baseline. No runtime performance improvement is claimed.

MangoHud 0.8.4 is installed; its frame logging and VKD3D timestamp profiling are separate gates. Per-frame timing must be captured without sparse interval sampling; diagnostic tracing is not enabled for ordinary A/B runs. Vulkan heap budget requires a separate source-side measurement. perf_event_paranoid=2; do not modify system settings automatically.
