# P7 — Command submission

## P7.1 — Accepted timeline accounting and failure-path audit

DXVK command list submission can issue sparse binds, transfer submissions, graphics work and additional WSI timeline-only submissions before returning. The original pre-increments the shared graphics/transfer values before calling the driver. If a call fails after earlier work was accepted, the counter includes a value never successfully submitted.

Change the four timeline-producing sites to encode the next value in the Vulkan request, then increment the shared counter only on success. Normal successful calls, barriers, ordering, semaphore values and submission counts are unchanged. Partial success retains the last accepted counters. A final transfer wait-only submission has no timeline signal and remains unchanged. "Accepted" is not "completed"; device loss remains terminal. The actual command-list submission function was extracted into a native mock-driver test, covering sparse, dedicated transfer, WSI and multiple command batches, with injected OOM and DEVICE_LOST at each driver call. Both SDK architectures passed syntax checks, and supported patch series compose.

This is a prerequisite for recovery, not a complete fix for the P6 self-deadlock. The original submit worker calls DxvkDevice::waitForIdle under its queue mutex on non-device-lost errors; the completion worker also waits for its own queue. Both can self-wait. Partial GPU work cannot be discarded or its resources recycled merely because a later submission fails; successful timelines also do not cover all WSI/externally dependent work. The queue needs a separate recovery/retirement path, with a terminal-error policy and actual driver-failure tests. Do not force fake fence completion, fabricate GPU completion, or introduce an unbounded device-idle wait as a universal fix. No FPS improvement is claimed.

Next stages: recovery and retirement, VKD3D queue complexity, submission allocation/reuse, batching and timeline wait overhead, command submission metrics, final audit. Main build remains stopped.

## P7.2 — Worker self-wait recovery

Replace the two calls from queue workers to DxvkDevice::waitForIdle (which first waits for their own queues) with a dedicated driver-idle recovery path. No internal queue mutex is held during the recovery. Serialize Vulkan device-idle access with the existing queue lock and external callback, as the public idle method does. Retry non-success/non-device-lost results at 50 ms intervals without retiring resources, and log the first failed idle result. A successful idle or actual device-lost response ends this recovery. Preserve device-loss status against concurrent non-loss error stores. Publish the error before the CPU submission notification. For a recovered non-device-lost command-list failure, forward to the existing completion worker, so normal internal CPU fence notifications and object release occur in queue order after the idle confirmation. No artificial Vulkan semaphore signal. Ordinary WSI presentation error handling remains unchanged.

This fixes the explicit CPU circular wait, not every GPU hang. Driver idle may still block on outstanding external semaphore dependencies, and persistent idle errors retain resources and keep retrying rather than incorrectly recycling in-use objects. Existing timeout-as-device-lost policy, device-loss presentation cancellation, and the upstream policy of allowing further submissions after non-device-lost command errors are not redesigned here. In particular, partially failed rendering followed by a present waiting for an unsignaled WSI semaphore is a remaining terminal-error handling risk. Do not claim complete recovery or FPS gains. A broader cancellation/retirement design needs tests of actual presenter and application teardown, not speculative state changes. Vulkan reference: https://docs.vulkan.org/refpages/latest/refpages/source/vkQueueSubmit2.html and https://docs.vulkan.org/refpages/latest/refpages/source/vkDeviceWaitIdle.html .

Native extracted-function tests cover four driver recovery outcomes, failed idle retries, operation with the internal queue mutex held by a different thread, and sticky device loss under concurrent stores. Repeated P7.1 submission injection and P6 lock/queue fixtures. Two SDK syntax checks and full patch composition passed. Main reference build remains stopped; driver-failure tests use mocks, not NVIDIA hardware.

## P7.3 — Submission FIFO
VKD3D uses a power-of-two circular submission array protected by the existing queue mutex. Constant-time enqueue/dequeue except geometric growth; move the wrapped prefix into the new half. Preserve FIFO, resource references, inflight counts and operation types. Explicit fatal allocation failure replaces unchecked out-of-bounds write when the void enqueue API cannot reserve space. This is not graceful OOM recovery.

## P7.4 — Reuse
Retain ring capacity, no per-entry allocation or shrinking. Realloc may copy storage during growth; explicit copy counts exclude allocator-internal copying.

## P7.5 — Batching
Preserve upstream VkSubmitInfo2 arrays, fallback splitting, staggering, semaphore dependencies and DXVK WSI extra submission. CPU FIFO optimization does not reduce Vulkan calls; cross-job batching requires further validation.

## P7.6 — Synchronization
Merge DXVK duplicate signals by maximum value and return, avoiding fallthrough insertion. Broadcast on VKD3D empty-to-nonempty transition and drain completion because the condition is shared by consumer and drain waiters. GPU waits unchanged.

## P7.7 — Audit
Actual ring transitions and pinned array reserve tested against reference deque: 1004068 operations, 11 growths, 2808 explicit wrapped-prefix copies versus 1948202165 calculated legacy dequeue copies. This is a synthetic workload, not a timing or FPS measurement; excludes allocator-internal copying and ordinary enqueue/dequeue copies. Three native concurrent trials each verify exact FIFO order, 40000 entries and 1600 drain tickets. Signal tracker: 20000 additions collapse to two monotonic notifications. All supported patch series compose. Repeated 800 submission scenarios, four recovery scenarios, 1728000 lock critical sections, 240000 mock DXVK queue entries; six SDK syntax checks passed. Initial failures were a generated log-string escape error and an incorrect expected drain-ticket count (400 rather than 1600 per trial); both fixed before publication. GPU work simulated; real driver failure and WSI cancellation risks from P7.2 remain, as does fatal OOM policy in ring growth. No complete build or game performance claims. Reference compilation stopped.
