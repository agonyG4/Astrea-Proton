# P2.0 — Kaiser CPU and Ampere specialization
Verified host: i5-10400F 6C/12T, GCC native Skylake, RTX 3060 Ti SM 8.6,
8192 MiB, NVIDIA 620.85.02, PCIe 3.0 x16, BAR1 8192 MiB, /dev/ntsync present.
BAR size is not a memory budget. Preserve Vulkan dynamic budgeting and residency.

DXVK startWorkers() uses logical processor count by default, with priority
buckets and low-priority workers. Compare automatic, 6, 8, 12 workers on
D3D11 workloads with cold and warm caches separately. No CPU affinity or
CPU-name heuristic. Compare P1 Skylake O2/O3 builds separately.
Keep NTSync and correctness flags; no AVX-512, fast-math or real-time priority.

Host advertises descriptor heap/buffer, graphics pipeline library, memory
budget/priority, pageable device local memory, pipeline binary, shader module
identifier and NV low latency2. Advertised does not mean active.
Pinned DXVK selects heap on proprietary NVIDIA >= 595.84.0 if supported.
Compare automatic vs heap disabled for DXVK and VKD3D independently;
check actual binding model in logs. Do not combine with P1 heap workaround.
SM 8.6 is CUDA compute capability; Vulkan shaders are compiled by the driver.
No nvcc -arch=sm_86 for Wine/DXVK/VKD3D. Keep RT, DLSS and quality unchanged.
Do not force 8 GiB allocations or discard shader caches.

Usage: scripts/astrea-hardware-ab.sh dxvk-6 -- command ...
Steam: /absolute/path/scripts/astrea-hardware-ab.sh dxvk-6 -- %command%
Other profiles: reference, dxvk-8, dxvk-12, dxvk-buffer, vkd3d-buffer.
Use a clean environment and matching game configuration. Reference preserves
existing environment; candidate profiles refuse conflicting env overrides.
Check effective options and workers in logs. Follow P0 repeat-run protocol;
prioritize p99/p99.9, VRAM and system memory. No measured gain yet.
Promote only validated candidates to hardware-aware defaults.
