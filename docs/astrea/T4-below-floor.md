# T4.2 — Below-floor cadence on NVIDIA

2026-12-13, DP-1 1920x1080 164999 mHz, advertised EDID range 48–165 Hz.
Existing live Typhon binary, not the new release. VRR policy Auto. Native
fullscreen mpv gpu-next / Vulkan Wayland, synthetic testsrc2 at 60, 25,
60 FPS, six seconds each; 1.5 second startup and six approximately 0.6 s
DRM property/doctor samples per run. No game, no Wine, no mode changes.
Release compilation overlapped the observation; not a latency benchmark.
Raw local evidence /tmp/astrea-vrr-t42.xBceWD/samples.jsonl.

```json
[
  {
    "fps": 60,
    "vrr_enabled_samples": 5,
    "samples": 6,
    "last_guard": "enabled=true blocked=false reason=none owner=Some(138) cadence_millihz=Some(60018) cooldown_until_ns=0 entries=40 recoveries=35"
  },
  {
    "fps": 25,
    "vrr_enabled_samples": 1,
    "samples": 6,
    "last_guard": "enabled=true blocked=true reason=sustained_below_floor owner=Some(142) cadence_millihz=Some(25597) cooldown_until_ns=6696015291902 entries=41 recoveries=35"
  },
  {
    "fps": 60,
    "vrr_enabled_samples": 5,
    "samples": 6,
    "last_guard": "enabled=true blocked=false reason=none owner=Some(146) cadence_millihz=Some(60027) cooldown_until_ns=0 entries=41 recoveries=35"
  }
]
```

CRTC VRR_ENABLED returned to zero on desktop after all clients exited.
25 FPS reached sustained_below_floor; fresh 60 FPS owner acquired VRR again.
This validates policy transition, not physical LFC, panel scan frequency or
same-owner recovery. The guard deliberately blocks sustained low cadence on
NVIDIA by default, and separately detects repeated crossings. It has an
existing startup override OBLIVION_ONE_VRR_FULLSCREEN_ANTIFLICKER=off.
Do not change the default on this evidence alone. A/B needs repeated same-owner
25/30/45/50/60 and crossing workloads, matching build and fixed configuration,
external visual/flicker assessment, presentation and latency metrics. A valid
counter is unavailable on this NVIDIA system; never interpret zero as evidence
of no repetitions, or infer a specific physical LFC multiplier from timestamps.
If the unguarded stable-low case is materially better and visually safe, consider
separately qualifying stable-below-floor versus recurrent crossings instead of
turning off all protection. No extra sleep or frame duplication in Proton.

Typhon release compiled successfully with unchanged source fingerprints,
SHA256 ff56ac2c3b049c90bed349bda773ac512edc8096a77bf33f9227557977655795;
not installed. Source includes concurrent development changes, so this is a
fingerprinted development build, not a clean-release qualification.
