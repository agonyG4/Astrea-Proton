# P1 integration audit

Audit reference: 330a380. Baseline is still building at 70546c9. Do not switch source trees or overwrite its dist until the baseline artifact is saved.
- Fixed a literal newline inside the graphics profile stamp's printf that broke Makefile parsing.
- Added explicit, mutually exclusive patch profiles: standard (GE graphics + Wayland + media), low-latency (alternative VKD3D, not stacked with GE VKD3D), descriptor-buffer (GE NVIDIA workaround), baseline (unmodified component trees).
- PipeWire remains optional (ASTREA_PIPEWIRE=1). All series verified on exact pinned trees in private indices. Build wrapper applies and verifies selected trees, checks rootless Podman and guards against concurrent builds. Refuses unknown edits or implicit profile switching. No destructive reset.
- Graphics ISA profile is separate; default baseline until benchmarks justify enabling Skylake O2/O3.
- NVIDIA wrapper rules remain experimental: no tested runtime prefix activation for CUDA/NVENC/OptiX. NVML still needs real Wine SDK build and clean package verification. Optional wrapper outputs can persist in dist; do not compare configurations in reused dist without verifying package contents.
- Full GE media backend and EM Wayland changes require rebase; do not imply they were integrated. Protonfixes deliberately omitted.
- No measured performance gain yet. Next gate is complete build, fresh disposable prefix smoke test, baseline preservation, followed by one-variable A/B.

Follow-up: passed dry-run expansion of all five NVIDIA configure targets using actual upstream source/common Make macros. Exclude generated NVML outputs and refreshed Wine headers from source-sync comparisons, pass optional NVIDIA flags explicitly through the SDK Make invocation, and refuse disabling a wrapper while its old artifacts remain in dist. Refuse staged edits when applying patches. These are static/build-infrastructure tests, not a successful runtime compilation.

Profile lifecycle: the guarded build wrapper now accepts restore with the exact currently selected patch profile and PipeWire setting. It restores only trees matching the pinned base or that exact patch result; unrelated/staged edits are rejected. Synthetic Git fixture verified apply, verify, repeat apply, refused implicit profile switch, refused unrelated changes, restore, and alternate profile with audio. Real patch series were checked separately against their pinned source trees. No live Wine/DXVK/VKD3D source mutation during baseline.
