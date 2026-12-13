# P4 — VRAM allocator optimization

## P4.1 — Hardware and allocator audit; bounded VKD3D chunk recovery

Kaiser: NVIDIA GA104 8 GiB, driver 620.85.02, full 8 GiB BAR1 aperture. On Dec 13 2026 the separate vulkaninfo process reported heap 0 device-local size 8 GiB, budget 7498170368 bytes (6.98 GiB), heap 1 system memory 11.60 GiB. NVML reported 339 MiB reserved and 718 MiB used. These are transient observations, not game budgets. Memory type 5 is device-local/host-visible/coherent on heap 0. VKD3D's existing ReBAR limit for automatic upload promotion is heap size /16 (512 MiB when enabled); full aperture does not grant exclusive residency. Keep this heuristic unchanged until workload measurements.

DXVK already has power-of-two chunk fallback, periodic budget refresh (500 ms), a reserved budget margin, empty-chunk cleanup, memory priorities, relocation and eviction. VKD3D has fixed 16/32 MiB suballocation chunks and immediately destroys fully freed chunks. It falls back to non-device-local memory after its preferred suballocation attempt fails. No blanket budget increase, no forced eviction, no change to image quality or memory type masks.

P4.1 adds bounded smaller-chunk recovery before the existing fallback. Successful normal-size allocations are unchanged. Only E_OUTOFMEMORY retries; other errors propagate. Shrink by half, never below the original request or the existing 2 MiB VA block size. 16 MiB can retry 8/4/2 MiB; 32 MiB can retry 16/8/4/2 MiB if the request fits. Existing flags, memory type selection, buffer creation/clearing and cleanup paths are preserved. E_OUTOFMEMORY may represent host or device allocation failure, not proof of VRAM exhaustion. Retries can increase allocation latency during pressure, and smaller chunks can increase allocation count; runtime fault-injection and workload tests are required. This is included in candidate patch profiles, not an installed or benchmark-validated default.

Native exact-helper boundary fixture and both SDK PE syntax checks passed. Standard/descriptor/low-latency composition verified; baseline compilation remains stopped. No performance or VRAM saving is claimed without runtime tests.
