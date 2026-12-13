# T5.1 — FIFO/commit timing observability

NVIDIA WSI already owns wp_fifo and wp_commit_timing for its Vulkan
surface. Wine must not duplicate requests on that child. Prior native
240-frame capture (/tmp/astrea-t2.Up2pnF) shows 240 barrier sets on
compositor surface 112. The surface trace lacked explicit terminal
barrier records, so it cannot establish the fallback rate or dwell time.

Typhon ae497bdc adds terminal events for presented, forward-progress
fallback and teardown, after exact barrier claim validation. Stale claims
do not emit terminal events. No pacing or buffer ownership changes.
The trace analyzer matches surface ID, generation and commit sequence,
reports incomplete captures and separates fallback from presented
settlement. Run with --self-test; legacy traces intentionally report
terminal events unavailable, not zero fallback rate.

The existing fallback is at least 34 ms (or 1.25 refresh periods).
FIFO v1 permits early release for forward progress; do not blindly
remove or shorten that path. Measure qualified visible, hidden, direct
and composited cases after installing the new binary.
Commit timing remains in the advertised presentation-clock domain;
the existing scheduler maps and revalidates requests. T5.2 will audit
release timing versus actual pageflip and avoid early presentation.
T4 full cadence retest: 87 passed, zero failures.
