# P4 — VRAM allocator optimization

## P4.1 — Hardware and allocator audit; bounded VKD3D chunk recovery

Kaiser: NVIDIA GA104 8 GiB, driver 620.85.02, full 8 GiB BAR1 aperture. On Dec 13 2026 the separate vulkaninfo process reported heap 0 device-local size 8 GiB, budget 7498170368 bytes (6.98 GiB), heap 1 system memory 11.60 GiB. NVML reported 339 MiB reserved and 718 MiB used. These are transient observations, not game budgets. Memory type 5 is device-local/host-visible/coherent on heap 0. VKD3D's existing ReBAR limit for automatic upload promotion is heap size /16 (512 MiB when enabled); full aperture does not grant exclusive residency. Keep this heuristic unchanged until workload measurements.

DXVK already has power-of-two chunk fallback, periodic budget refresh (500 ms), a reserved budget margin, empty-chunk cleanup, memory priorities, relocation and eviction. VKD3D has fixed 16/32 MiB suballocation chunks and immediately destroys fully freed chunks. It falls back to non-device-local memory after its preferred suballocation attempt fails. No blanket budget increase, no forced eviction, no change to image quality or memory type masks.

P4.1 adds bounded smaller-chunk recovery before the existing fallback. Successful normal-size allocations are unchanged. Only E_OUTOFMEMORY retries; other errors propagate. Shrink by half, never below the original request or the existing 2 MiB VA block size. 16 MiB can retry 8/4/2 MiB; 32 MiB can retry 16/8/4/2 MiB if the request fits. Existing flags, memory type selection, buffer creation/clearing and cleanup paths are preserved. E_OUTOFMEMORY may represent host or device allocation failure, not proof of VRAM exhaustion. Retries can increase allocation latency during pressure, and smaller chunks can increase allocation count; runtime fault-injection and workload tests are required. This is included in candidate patch profiles, not an installed or benchmark-validated default.

Native exact-helper boundary fixture and both SDK PE syntax checks passed. Standard/descriptor/low-latency composition verified; baseline compilation remains stopped. No performance or VRAM saving is claimed without runtime tests.

## P4.2 — Fragmentation candidate
VKD3D currently uses exact fit then largest suitable free range within a compatible chunk. ASTREA_VKD3D_BEST_FIT=1 selects the smallest suitable range instead, retaining exact-fit and alignment checks, chunk traversal, coalescing and zeroing. This may preserve large gaps, but can also create small unusable holes or regress CPU time; default remains upstream. No cross-chunk scanning or speculative caching.

## P4.3 — Budget freshness
DXVK refreshes the driver budget before reclaiming reusable blocks when a device-local allocation would exceed the cached budget, at most once per 50 ms since the last budget query. No clock read on a healthy budget. Periodic 500 ms refresh and all existing driver/internal reservations remain. Overflow-safe comparison of allocation size to remaining budget. Extra driver queries occur only near exhaustion, under existing allocator serialization; cost must be tested.

## P4.4 — ReBAR
ASTREA_VKD3D_REBAR_1_8=1 is a bounded NVIDIA-only candidate on the existing largest device-local heap HVV topology. Changes automatic promotion ceiling from heap/16 to heap/8 (512 to 1024 MiB on Kaiser); not an increase to total VRAM or a residency guarantee. Original ceiling remains default. Explicit GPU_UPLOAD behavior and driver budget remain unchanged. More pinned upload allocations may compete with textures; test before enabling.

## P4.5 — Priority
DXVK avoids a redundant vkSetDeviceMemoryPriorityEXT on device-local allocations when initial priority was already provided via VkMemoryPriorityAllocateInfoEXT and memoryPriority is enabled. Preserve other paths and priority values. Vulkan specification: https://docs.vulkan.org/spec/latest/chapters/memory.html . VKD3D residency API reviewed; it updates priorities for non-suballocated device-local memory. No forcing high priorities, fake residency or changes to fence semantics. Potential ordering of concurrent priority updates requires separate correctness tests, not an untested spinlock rewrite.

## P4.6 — Eviction
DXVK skips eviction when exactly one full maximum-sized chunk fits in the remaining budget (previous strict less-than test would still scan and demote); subtraction avoids overflow. Preserve existing two-stage demotion and promotion, defrag and resource relocation. No forced DMA transfers or asynchronous clear changes. VKD3D queue timeline already tracks allocation clears; actual PCIe traffic/residency need workload measurements. Five changes are candidates, not benchmark-validated production defaults.

Composition checks cover standard/descriptor/low-latency. Six SDK syntax checks on changed memory/resource translation units, both architectures, passed; no full DLL link or game test. Baseline build remains stopped.

## P4.7 — Integrated allocator audit

Revised P4.3 to reclaim empty chunks using the upstream fast path first; only refresh the budget on an actual prospective rejection, rate-limited to 50 ms. This avoids the extra heap scan on successful allocations. Trade-off: a stale budget can still cause early empty-chunk reclaim before the refresh; avoid a healthy-path scan solely to prevent that. After refresh retry reclamation only if needed. Use a common subtraction-based fit predicate for allocation, empty-chunk cleanup and eviction; preserves exact-fit and avoids unsigned addition overflow. No margin changes.

The reproducible test-vram.py extracts actual patched DXVK budget and VKD3D retry/range selection, split and coalescing functions from private Git index trees. Tests 409,600 small budget combinations plus UINT64_MAX boundaries and 200,000 deterministic allocate/free operations across both range policies, checking alignment, non-overlap, complete address coverage and final coalescing with mocked allocation metadata. This does not execute real Vulkan calls or prove a performance advantage for Best Fit. SDK syntax checks repeated for both DXVK PE architectures. All candidate patch profiles compose. The upstream VKD3D allocator collapses failed memory-type attempts into E_OUTOFMEMORY, so retry eligibility is HRESULT-level, not guaranteed device OOM. Keep bounded retry; driver-failure injection and full runtime validation remain required. Initial priority pNext vs dynamic update verified against Vulkan memory specification. ReBAR remains opt-in. No changes to explicit residency counts, D3D12 fence semantics or transfer synchronization. No claim of improved FPS or reduced physical residency yet. Main build remains stopped.
