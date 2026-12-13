# P6 — Synchronization and scheduling

## P6.1 — NTSync backend and kernel ABI validation

Kaiser: i5-10400F, 6 physical cores/12 logical CPUs (siblings 0/6 through 5/11), CachyOS Linux 7.3.8-1-cachyos. /dev/ntsync exists, mode 0666, ntsync module loaded. Pinned Valve Wine server/inproc_sync.c already opens NTSync by default and disables FSync when successful; if NTSync is disabled/unavailable it uses FSync where supported and enabled, otherwise server synchronization. Proton defaults WINEFSYNC=1 unless PROTON_NO_FSYNC/nofsync is set. PROTON_NO_NTSYNC is independently respected. Do not override compatibility flags, force affinity or alter the host scheduler. No Wine patch warranted by this audit.

scripts/astrea-test-ntsync.sh compiles against the exact pinned Wine server/ntsync_tmp.h, not whichever header happens to be installed on the host. Uses a private device instance and temporary test objects, no existing Wine prefix, no game or system modification. Bounded waits and a process timeout. Tests actual kernel events (auto/manual/reset/timeout), semaphores, WaitAll atomicity, WaitAny index, recursive and abandoned mutexes and 10000 cross-thread event round trips. Three runs passed on Kaiser. Timings are descriptive host microbenchmarks only, not a comparison against FSync or proof of game FPS improvement. Steam runtime device accessibility, actual per-prefix backend selection and game compatibility still need validation with the finished Proton distribution. Main build remains stopped.

For runtime validation later, inspect wineserver's startup messages in a fresh test prefix with PROTON_LOG=1. Never switch synchronization backends mid-session. The next stages should examine queue wait predicates, wakeups, cache contention and scheduling separately; avoid changing spin counts or thread priority without evidence.

## P6.2 — Contention
RecursiveSpinlock and ScopedDeviceLock contested acquisition use a relaxed owner read before CAS. Busy owners no longer require a locked RMW on every probe. Successful CAS remains acquire and unlock remains release or stronger. No changes to recursive ownership or scoped guard lifetime.

## P6.3 — Active wait
Keep upstream spin counts and yield behavior (200/2000 probes). Read-before-CAS reduces write traffic while waiting; no unmeasured adaptive spin threshold or real-time scheduler change.

## P6.4 — Atomic ordering
TicketLock ticket allocation and owner-only increment read use relaxed ordering; acquisition of serving remains acquire. try_lock now acquires the serving value to synchronize with the previous owner's release rather than relying on the unrelated ticket counter. Spinlock initial probe uses relaxed ordering; successful exchange still acquires. GPU idle statistic uses relaxed operations (advisory only).

## P6.5 — Wakeups
Separate DXVK finish-ready condition from submit-empty condition. The sole submit and finish workers get a notification on their respective empty-to-nonempty transitions; submit-empty waiters broadcast only on transition to empty. Existing completion notifications and generic resource predicates preserved. On failed forwarding, notify capacity waiters when the submit entry is removed without entering finish queue. Wake both workers at shutdown. VKD3D's queue_cond is shared with drain waiters: do not blindly coalesce it or change drain ordering. Threaded invariant tests planned for P6.7.

## P6.6 — Scheduling
Host --sched optionally collects leader-thread Cpus_allowed_list and voluntary/nonvoluntary context-switch counters. Explicit PIDs only, recheck identity, unavailable metrics stay missing. These are leader counters, not sums across threads. No pinning, priorities, SMT disabling or kernel policy changes. Existing topology experiment remains opt-in; a fixed mask would compete with game and driver workers. Live two-sample smoke test passed. All supported patch profiles compose; eight SDK syntax checks on actual changed DXVK units passed. No runtime performance measurement or complete build. Main build remains stopped.

## P6.7 — Concurrency audit

Fix upstream ScopedDeviceGuard move constructor reading its own uninitialized m_lock instead of other.m_lock. Transfer ownership with std::exchange(other.m_lock,nullptr); guard self-move assignment before unlocking. This is a correctness fix, not a performance claim.

The test-sync.py runner reconstructs the complete DXVK patch tree from the pinned revision. It executes actual patched spinlock, ticket lock, recursive lock and scoped-device lock code with native thread helpers, and extracts submit/present/idle methods plus queue forwarding and retirement transitions into a mock-GPU fixture. Three trials of 576000 critical sections and 80000 queue entries each, including a failure-only queue, completed. Tests check exclusivity, recursive ownership, guard move ownership, exactly-once processing, capacity progress and idle wakeups. The tests do not prove formal freedom from starvation, execute Vulkan calls or measure game latency. Repeated all patch composition and 16 telemetry unit tests.

Remaining upstream correctness issue: DXVK submission and completion workers call DxvkDevice::waitForIdle() on non-device-lost errors; that function first waits on their own queues, and the submit worker also holds m_mutex. This can self-deadlock. P6.5 fixes the missing capacity wakeup after a failed entry is retired, not the earlier recovery deadlock or GPU resource lifetime under partially submitted work. Defer recovery redesign to P7: inspect partial submissions, timeline signaling and object retirement; test with driver-failure injection. Do not merely unlock m_mutex and call the same self-waiting function or release GPU-referenced resources early. No new changes to spin thresholds, CPU affinity, priorities, or NTSync fallback. Complete binary build and game validation remain pending; reference build stays stopped.
