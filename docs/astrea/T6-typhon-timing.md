# T6.4 — Typhon timing boundary

Reflex sleep is owned by the application and driver. Wayland FIFO,
Commit Timing, and presentation feedback communicate presentation
constraints and outcomes, not the simulation/input markers. Do not
invent a compositor Reflex API, synthesize markers, force boost,
or add a second limiter. Preserve the existing game content hint
and exact sampled-content ownership, fixed/variable scheduler gates,
explicit sync and direct scanout.

Add a single-connection protocol analyzer binding feedback and target
to the next commit, consuming the timestamp once, handling ID reuse
and reporting signed actual-minus-requested timing in the advertised
clock domain. This measures presentation-target error, not input-to-
photon latency. Do not correlate Reflex IDs to Wayland IDs by number.

Self-test passed. Existing native NVIDIA capture, not a Reflex game:
```json
{
  "counts": {
    "untimed_presented": 1,
    "timed_commits": 237,
    "duplicate_feedback": 1,
    "ambiguous_terminal_excluded": 1,
    "timed_presented": 232,
    "pending_ambiguous_feedback": 0,
    "pending_feedback": 5,
    "pending_timed_feedback": 4
  },
  "clock_ids": [
    1
  ],
  "target_error_ms_by_surface": {
    "3": {
      "matched": 232,
      "early": 0,
      "min": 0.286089,
      "median": 0.502089,
      "max": 6.857089
    }
  }
}
```

Full compiled Wine game A/B with real markers and KMS trace remains
pending. T6.4 integration is observability and ownership verification;
no measured scheduling improvement or new compositor pacing policy.

Duplicate active feedback IDs are quarantined until their terminal event;
ambiguous matches are excluded, not counted as successful presentation.
