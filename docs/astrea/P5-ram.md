# P5 — Host memory management

## P5.1 — Idle partial allocation-cache reclamation

Kaiser has 16 GiB DDR4 installed, approximately 15 GiB usable Linux RAM and 15 GiB swap. At the start of this audit 8.8 GiB RAM was available; 5.1 GiB swap remained occupied; zram reported 4.81 GiB original data and 1.60 GiB resident backing. This is a desktop observation, not game memory pressure or a mandate to clear swap.

DXVK staging buffers already release their owning reference on reset, with command lifetime and fence-based upload throttling managed separately. Retain that design. The shared allocation cache reclaims full lists periodically but partial free lists previously had no timed reclamation. A partial list has less than one batch of allocations (normally 256 KiB) per size class and memory type; the actual backing chunk it pins can be larger. Reclaim a partial list after two seconds without insertion, measured from the first maintenance observation. Reset its idle marker on insertion; no extra clock read on the producer path. Detach under the existing free-list mutex, release it before freeing under the already-held allocator mutex, then run existing full-list cleanup. No additional lock nesting between free/pool mutexes; producer releases cache locks before acquiring allocator mutex. Only previously returned allocations are affected. No new GPU fences, changes to resource lifetime or staging size. Partial lists were not included in full-list cache-size accounting; do not modify that accounting here.

Risk: after a quiet interval, a later allocation burst may have to refill caches; real workload A/B and RAM measurement required. Savings depend on backing chunk occupancy, not simply list bytes. Included in candidate patch profiles; not installed. Exact extracted FreeList state transition fixture and SDK syntax checks in both architectures passed. Patch composition verified. The main reference build remains stopped.

## P5.2 — Upload memory profile
DXVK config dxvk.astreaLowMemory=True halves the D3D11 staging in-flight threshold from 192 to 96 MiB on 64-bit and 48 to 24 MiB on 32-bit, in initializer and immediate context. This is an in-flight accounting threshold, not a hard total RAM cap; large individual allocations still fit and the current batch is accounted separately. Preserve flush thresholds, mapping semantics, fence target calculation and D3D9 policy. Default unchanged; reduced overlap can reduce streaming throughput.

## P5.3 — Scratch reuse
ASTREA_VKD3D_LOW_MEMORY=1 caps returned idle scratch buffers, by nominal block size, to 16 MiB each for device storage/uniform upload and 128 MiB for indirect preprocess, retaining at least four blocks and respecting upstream count limits. For NVIDIA 4 MiB DGC blocks this is 32 vs 128 idle blocks; for 32 MiB blocks 4 vs 128. Not a cap on live buffers or actual residency. Default unchanged; measure allocation churn, frametimes, RAM and VRAM.

## P5.4 — Memory pressure
Host collector --pss optionally reads /proc/PID/smaps_rollup for explicit PIDs, recording proportional resident memory, private clean/dirty memory and swap/SwapPss in bytes. Verify PID identity after read; unavailable fields remain absent. Page-table walk may be expensive; disabled by default and intended for memory diagnosis, not final FPS measurements. Existing PSI and swap rates stay system-wide. No sysctl, swapoff, ZRAM or cgroup changes.

## P5.5 — Wine allocator review
Pinned heap.c already coalesces neighboring free blocks, releases empty secondary subheaps, and decommits trailing free regions with one-block hysteresis. virtual.c already implements MEM_DECOMMIT and MEM_RESET via existing mechanisms. No patch: changing reset semantics, decommit granularity or LFH heuristics without a workload and Wine regression tests risks compatibility and page-fault churn. Profile PSS and SwapPss first.

## P5.6 — Transfer metadata retention
VKD3D transfer worker owns a swapped-out metadata array. Reclaim arrays >=1 MiB nominal capacity after eight consecutive batches using at most a quarter of capacity; reset the streak when usage is higher. No GPU allocation/free or resource lifetime changes. Producer and worker arrays swap under existing lock; worker reclaims only its private array after processing. Coalesce condition signals on empty-to-nonempty transitions, including stop sentinel; one consumer checks count under same mutex. Could cause allocation churn after large bursts; validate with threaded stress tests in P5.7. No synthetic or runtime FPS gain claimed.

All supported patch profiles compose. Ten syntax checks of affected DXVK/VKD3D units using SDK compile flags, both architectures, passed. Live two-sample PSS collector smoke test passed. No complete build/link or game validation; main build remains stopped.

## P5.7 — Integrated RAM audit

The original VKD3D transfer-worker shutdown enqueues a null resource sentinel, requiring a successful array reservation. If that fails under memory pressure, pthread_join can wait indefinitely. Replace the sentinel with a zero-initialized stop flag under the existing mutex. Signal unconditionally at shutdown; the single consumer drains all queued entries before exiting. Preserve the original requirement that producers are quiescent before cleanup. This does not fix unrelated upstream allocation failure handling or driver semaphore hangs.

The test-transfer-worker.py extracts the real patched worker, enqueue and stop functions and runs three native pthread stress trials with mocked resource references, semaphore completion and array allocation. Each covers 302160 entries (large alternating arrays, reclamation, four producers, pending work at shutdown), verifies balanced references, and tests idle/draining shutdown with allocation failure enabled. This is not a Vulkan runtime test. Repeated P5.1 idle-cache test, P4 budget/range tests and 16 telemetry unit tests. Six SDK syntax checks on VKD3D memory/device/command files across both architectures, plus full patch composition, passed. Low Memory profiles remain opt-in; their cap arithmetic and existing fence semantics reviewed, but runtime performance is unknown. The original VKD3D scratch-cache warning can be frequent with intentionally smaller limits; monitor log overhead in game tests. No host ZRAM or Wine allocator policy changes. Main compilation remains stopped.
