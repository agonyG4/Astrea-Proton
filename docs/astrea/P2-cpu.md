# P2.1 — Comet Lake CPU specialization

Kaiser: six physical cores, twelve SMT threads (siblings 0/6 through 5/11), 12 MiB L3. Host intel_pstate powersave; no global scheduler, governor, affinity or frequency changes. Baseline currently runs in the existing SDK build directory.

Add independent ASTREA_WINE_CPU_PROFILE=skylake-tune. Native 64-bit Wine C/C++/preprocessor flags append -mtune=skylake while retaining upstream -march=nocona, O2, aliasing and overflow semantics. Do not use AVX2 globally in Wine or alter its PE code until context-switch/unwind/exception compatibility is established. All other packages and 32-bit compiler flags unchanged. A dedicated stamp invalidates Wine configuration when the profile changes. Real GNU Make macro expansion and stamp tests passed; full Wine compilation/runtime not yet tested.

Graphics tuning remains independent: ASTREA_GRAPHICS_PROFILE=skylake-o2 or skylake-o3. Compare one variable at a time. The actual baseline DXVK and VKD3D cross files confirm nocona/core-avx2/O2.

DXVK already assigns its pipeline workers lowest priority, with separate high/normal/low job eligibility. Its GetSystemInfo-based worker count does not consult process affinity. Do not globally halve worker count or change CPU affinity without cold shader-cache and warm gameplay measurements. Existing dxvk.numCompilerThreads permits 6/8/12 comparisons without code modifications. VKD3D has dedicated cache, submission and fence workers, not the same pool architecture; leave untouched for P6/P7.

## P2.2 — DXVK topology worker candidate

Recovered the exact tree from the successful native policy tests and SDK MinGW compile/link test. Runtime opt-in dxvk.astreaTopologyWorkers (default false); explicit worker count wins. Budget is eligible physical cores plus half of eligible additional SMT threads, rounded down. Kaiser full affinity yields 9. Unknown topology falls back to available logical count, multi-group systems to the original count. No affinity or priority changes. Full patched DXVK has not been compiled or run.

## P2.3 — Worker statistics ordering

The two worker progress counters are advisory statistics, not synchronization primitives. Use relaxed atomic increments and loads; the mutex/condition variables still own queue synchronization. This is a semantic cleanup with no guaranteed speedup: x86 locked RMW instructions may be identical. Preserve worker notification and shutdown semantics pending ownership and contention measurements. No broad lock-free rewrite.

## P2.4 — Worker counter cache isolation

Kaiser reports 64-byte cache lines, 32 KiB L1D and L1I, 256 KiB L2 per core and 12 MiB shared L3. The DXVK command-stream path already separates counter and queue mutexes using cache-line alignment; leave it unchanged. Pipeline worker progress counters, however, were adjacent to each other and the queue mutex. Place total and completed in a two-line aligned structure with explicit compile-time size/offset assertions, separate from queue state. The structure is 128 bytes (112 bytes of counter padding), per pipeline worker pool, not per pipeline or command. No changes to worker priority, locking or queue semantics. Clamp advisory snapshot total to completed when relaxed reads observe an inconsistent pair. Native allocation/layout test and SDK Windows compile/link passed; full DXVK runtime and cache-coherency performance remain unmeasured. No claim of measured FPS improvement. Shared completed-counter true sharing remains; investigate per-worker aggregation only if profiling warrants it.

## P2.5 — Command stream notification coalescing

The two DXVK shared command-stream queues have one consumer whose wait predicate is tested under the same queue mutex. Both dispatchChunk and injectChunk now notify only on the empty-to-nonempty transition of the combined shared queues. A busy consumer will drain local work, check high-priority injection as before, and recheck the shared predicate before sleeping. Notification remains under the mutex; shutdown still notifies unconditionally, synchronization sequence counters and condition variables are unchanged. Publish the high-priority flag before notifying. No speculative branch hints or CPU pinning. The model test exercises two producers and one consumer, deterministic bursts, FIFO per queue and concurrent drain, 320,000 total jobs across eight trials. It is a protocol model, not a test of the actual DXVK command stream. Actual patch composition validated against the pinned DXVK base; real runtime latency, wakeups and game performance remain unmeasured.

## P2.6 — Link-time optimization and PGO feasibility

The pinned SDK (GCC 14-win32, Meson 1.7.0) successfully built and linked a C static archive into a C++ PE DLL with and without Meson b_lto=true, b_lto_threads=2. The exported API remained present. A separate b_pgo=generate DLL also compiled and linked; it was not executed, so no PGO data exists.

ASTREA_LTO=off|dxvk|vkd3d-proton|dxvk-nvapi|all is independent of ISA/optimization level. Only selected x86_64 PE Meson targets get LTO; Wine, 32-bit and other packages retain their flags. Per-component stamps invalidate configuration independently when enabled/disabled. LTO defaults off pending full library compilation and A/B testing; two LTO jobs limit each link's worker count, not global memory consumption. No global fast-math or ABI-affecting flags. Test first with one component, monitor RAM/swap and preserve the reference build. The probe validates the toolchain, not the full production DLL.

PGO remains a research gate: instrument and execute the exact final source revision/compiler/flags in a disposable prefix, preserve generated per-object gcda data and original object paths, check coverage and missing/mismatched profiles, then rebuild with use and compare against the non-instrumented equivalent. Do not ship instrumented DLLs or mix arbitrary games/profile versions. No PGO use profile is provided until real execution data can be collected and verified.

## P2.7 — CPU integration audit

Validated DXVK tree f5125660004331637ad24e018dbc5ddb8bfd36f1 with real compile_commands.json from the reference SDK build. A disposable source-only overlay, with unchanged files symlinked to the reference source, substituted all modified files without changing the build tree. GCC -fsyntax-only passed for x86_64 dxvk_cs.cpp, dxvk_device.cpp, dxvk_options.cpp and dxvk_pipemanager.cpp, plus i386 dxvk_cs.cpp and dxvk_pipemanager.cpp. These are translation-unit checks, not full object generation, final library linking or runtime tests. The actual SDK plain MinGW ar also successfully archived GCC LTO objects and linked a Skylake PE DLL with its export intact.

Reviewed topology fallback and manual override, queue empty-to-nonempty predicate under the same mutex, shutdown notifications, advisory relaxed counters and cache-line isolation. Retain original worker count as the default until game tests, and retain baseline compiler/LTO profiles. PGO training/use, production link and runtime A/B remain open. No performance benefit is claimed without those tests.

Reproduce the native regression fixtures on clean or already-patched source with scripts/astrea-test-cpu.sh. It prepares the pinned DXVK CPU tree using a private index and leaves the real source and build directory untouched. The reference build remained on its original branch throughout the audit.
