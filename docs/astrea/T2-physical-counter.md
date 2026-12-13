# T2.4 — Physical counter and presentation flag qualification
Native NVIDIA 620.85.02, RTX 3060 Ti, live Typhon atomic DP-1 164.999 Hz.
Read-only, separate DRM fd, no modeset or session restart. Four samples per
CRTC, at 50 ms spacing. Relative-zero legacy vblank query is diagnostic only,
not a proposed per-frame ioctl. Run with a timeout.
```sh
timeout 25s python3 scripts/astrea-drm-sequence-probe.py /dev/dri/card1
```
Results (errno distribution; zero means successful call):
```json
{
  "get_sequence": {
    "95": 16
  },
  "wait_vblank_relative_zero": {
    "95": 16
  }
}
```
The complete per-CRTC results can be reproduced with the probe. The native
presentation trace had 234/234 feedbacks matched to distinct pageflips within
1 us, raw feedback sequence zero, flags 1 (vsync) only. DRM parser forwards
the event sequence; the scheduler's synthetic logical sequence is not MSC.
Do not substitute it or extrapolate a counter from timestamps. A separate
successful counter query would still require event-time association and wrap
validation before use. Preserve existing zero behavior until a real MSC is
qualified. Do not issue an ioctl per frame just for feedback.

Flags audited against the installed presentation-time XML: vsync means actual
hardware synchronized presentation; hw_clock requires hardware-derived timing;
hw_completion requires hardware signalling actual presentation start; zero_copy
requires client buffer scanout without composition. Existing Typhon source sets
vsync for synchronized pageflips, zero_copy for direct scanout, and does not
claim hw_clock/hw_completion. Native composited run supports conservative
vsync-only reporting. Clock monotonicity and KMS trace agreement alone do not
prove hardware timestamp origin or display start. Protocol v2 does not send
v3 fixed_rate/variable_rate flags. Direct/tearing and Wine qualification remain
for T3/T4 and full runtime validation.

Decision: complete native audit without speculative runtime changes. Retain
the conservative flags and sequence behavior; no claim of performance gain.
