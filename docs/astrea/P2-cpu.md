# P2.1 — Comet Lake CPU specialization

Kaiser: six physical cores, twelve SMT threads (siblings 0/6 through 5/11), 12 MiB L3. Host intel_pstate powersave; no global scheduler, governor, affinity or frequency changes. Baseline currently runs in the existing SDK build directory.

Add independent ASTREA_WINE_CPU_PROFILE=skylake-tune. Native 64-bit Wine C/C++/preprocessor flags append -mtune=skylake while retaining upstream -march=nocona, O2, aliasing and overflow semantics. Do not use AVX2 globally in Wine or alter its PE code until context-switch/unwind/exception compatibility is established. All other packages and 32-bit compiler flags unchanged. A dedicated stamp invalidates Wine configuration when the profile changes. Real GNU Make macro expansion and stamp tests passed; full Wine compilation/runtime not yet tested.

Graphics tuning remains independent: ASTREA_GRAPHICS_PROFILE=skylake-o2 or skylake-o3. Compare one variable at a time. The actual baseline DXVK and VKD3D cross files confirm nocona/core-avx2/O2.

DXVK already assigns its pipeline workers lowest priority, with separate high/normal/low job eligibility. Its GetSystemInfo-based worker count does not consult process affinity. Do not globally halve worker count or change CPU affinity without cold shader-cache and warm gameplay measurements. Existing dxvk.numCompilerThreads permits 6/8/12 comparisons without code modifications. VKD3D has dedicated cache, submission and fence workers, not the same pool architecture; leave untouched for P6/P7.

## P2.2 — DXVK topology worker candidate

Recovered the exact tree from the successful native policy tests and SDK MinGW compile/link test. Runtime opt-in dxvk.astreaTopologyWorkers (default false); explicit worker count wins. Budget is eligible physical cores plus half of eligible additional SMT threads, rounded down. Kaiser full affinity yields 9. Unknown topology falls back to available logical count, multi-group systems to the original count. No affinity or priority changes. Full patched DXVK has not been compiled or run.

## P2.3 — Worker statistics ordering

The two worker progress counters are advisory statistics, not synchronization primitives. Use relaxed atomic increments and loads; the mutex/condition variables still own queue synchronization. This is a semantic cleanup with no guaranteed speedup: x86 locked RMW instructions may be identical. Preserve worker notification and shutdown semantics pending ownership and contention measurements. No broad lock-free rewrite.
