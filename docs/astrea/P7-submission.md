# P7 — Command submission

## P7.1 — Accepted timeline accounting and failure-path audit

DXVK command list submission can issue sparse binds, transfer submissions, graphics work and additional WSI timeline-only submissions before returning. The original pre-increments the shared graphics/transfer values before calling the driver. If a call fails after earlier work was accepted, the counter includes a value never successfully submitted.

Change the four timeline-producing sites to encode the next value in the Vulkan request, then increment the shared counter only on success. Normal successful calls, barriers, ordering, semaphore values and submission counts are unchanged. Partial success retains the last accepted counters. A final transfer wait-only submission has no timeline signal and remains unchanged. "Accepted" is not "completed"; device loss remains terminal. The actual command-list submission function was extracted into a native mock-driver test, covering sparse, dedicated transfer, WSI and multiple command batches, with injected OOM and DEVICE_LOST at each driver call. Both SDK architectures passed syntax checks, and supported patch series compose.

This is a prerequisite for recovery, not a complete fix for the P6 self-deadlock. The original submit worker calls DxvkDevice::waitForIdle under its queue mutex on non-device-lost errors; the completion worker also waits for its own queue. Both can self-wait. Partial GPU work cannot be discarded or its resources recycled merely because a later submission fails; successful timelines also do not cover all WSI/externally dependent work. The queue needs a separate recovery/retirement path, with a terminal-error policy and actual driver-failure tests. Do not force fake fence completion, fabricate GPU completion, or introduce an unbounded device-idle wait as a universal fix. No FPS improvement is claimed.

Next stages: recovery and retirement, VKD3D queue complexity, submission allocation/reuse, batching and timeline wait overhead, command submission metrics, final audit. Main build remains stopped.
