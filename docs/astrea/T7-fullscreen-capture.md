# T7 — Fullscreen, overlay and capture integration

Typhon commits:
- 6c3c1d3e: re-offer explicitly withdrawn eligible allocation hint,
  preserve an established XB30 allocation floor across temporary overlays.
  Structural/color rejection still withdraws the offer.
- e5330b77: staged GPU screencopy explicitly demands composed primary,
  invalidates the direct candidate observation, and cannot be hidden by
  independent cursor service. No change to the allocation hint.
- f5efcb7c: static capture and re-entry planner regression.
- 11ed04a4: staged capture cannot be delayed by VRR secondary hold.

Existing hybrid composition already disables split-primary omission when
screencopy targets are present and declines independent overlay refresh
while staged capture exists. Window capture uses a separate frozen scene.
Keep lock/session capture-ticket checks, exact buffer ownership, KMS
validation, explicit synchronization, and color eligibility unchanged.
Do not force an overlay plane merely because the game is fullscreen.

Verified tests (before the final secondary-hold amendment):
9 allocation-feedback, 6 overlay-promotion, 34 fullscreen occlusion,
32 direct lease, 16 presentation-direct and GPU screencopy = 97
distinct passing tests. The nine screencopy tests are included in the
16, not counted again. T5 targeted regressions: 28 passed.
Final amendment requires fresh binary retest.
Actual Alt+Tab, recording, overlay transition and direct re-entry on
the updated compositor have not been physically qualified. No measured
latency improvement; no new feature flags or installation.

T8 must distinguish SDR 10-bit framebuffer precision from HDR
transfer function, color-space metadata and display capability.
