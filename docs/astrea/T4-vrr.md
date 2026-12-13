# T4.1 — VRR policy and cadence integration

Typhon live control: DP-1 active 164999 mHz, EDID vertical range 48–165 Hz,
VRR auto, atomic capable. EDID is advertised range, not proof of LFC.
At 25 FPS, 40 ms content periods exceed the nominal 20.833 ms lower
refresh bound. Do not force fixed 48 Hz or claim a specific LFC multiplier.

The Wine-owned root carries the T0 game hint. The Vulkan child owns WSI
presentation. Typhon nominates a focused visible topmost game owner under
Auto, respects explicit app Off and output Off, and excludes lock, workspace
transitions, popup/interactive states. Fullscreen cadence ownership does
not depend on the game hint. Commit sequences are globally allocated;
the maximum among owner surfaces is not a comparison of independent counters.
Cadence qualification follows actual presentation, output epoch and owner;
cursor-only updates are separate. Do not invent physical sequence evidence.

Pinned DXVK and VKD3D already negotiate present wait/id and EXT timing
according to per-surface features. GE's bounded drain waits remain in the
standard profile. No added sleep, forced FIFO, fixed FPS cap or compositor
protocol duplication.

Development Typhon test binaries: 67 VRR cadence tests, two windowed
eligibility tests and three root content-type tests passed. These are
not a physical VRR/LFC or Wine performance qualification.
Next: integrated Wine with T0 flags, capture below/above-floor workload,
focus and fullscreen transitions, compare real pageflip cadence and
guard state. Keep driver/compositor defaults unless measured benefit.
