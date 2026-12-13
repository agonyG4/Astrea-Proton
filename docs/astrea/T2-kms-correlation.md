# T2.2–T2.3 — Presentation clock and pageflip correlation
Native Vulkan control on the live Typhon session, 240 frames at 640x480.
Capture started/stopped with astreactl presentation trace, no restart.
Raw traces remain local in /tmp/astrea-t2.Up2pnF. Build concurrently active.
Use astrea-kms-correlation.py on simultaneous single-output traces.
Clock announcement must be CLOCK_MONOTONIC. Nearest timestamp matching is
not proof of unique frame ownership or optical display timing.

```json
{
  "pageflip_records": 281,
  "feedbacks": 234,
  "within_tolerance": 234,
  "distinct_matched_pageflips": 234,
  "tolerance_ns": 1000,
  "median_difference_ns": 548.5,
  "max_difference_ns": 957,
  "zero_sequence_feedbacks": 234,
  "flags_raw": {
    "1": 234
  }
}
```

Source audit: native/drm.rs preserves drm_event_vblank.sequence; pageflip.rs
constructs FramePresentation from the raw sequence and timestamp;
compositor/state/frames.rs sends the sequence unchanged. The scheduler
separately uses a timestamp-derived logical counter when raw sequence is
zero. Do not publish that scheduler counter as a physical MSC: it is not
a verified hardware retrace count, especially with VRR, missed flips or
output changes. The presentation-time spec defines MSC-compatible sequence
and specifies zero for outputs lacking a retrace count in described cases.
Need direct DRM evidence of raw sequence availability before changing policy.
No claim that the driver itself is at fault; source path is consistent with
observed zeros, but trace lacks raw DRM counter. Verify driver/CRTC support
and 32-bit rollover before changing protocol sequence semantics.

Timestamps of all 234 observed feedbacks match a KMS trace timestamp within
1 us. Flags are raw vsync only; do not assert HW_CLOCK or HW_COMPLETION
without backend qualification. Native composited control, not Wine or direct
scanout. Next validate actual Wine child surface and fullscreen direct path.
No Typhon source modification or runtime policy change.
