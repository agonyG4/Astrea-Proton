# P1 — First imported patch series

GE source revision: e981725a5170b68a59b24cdc8360cd78e47960fb (GloriousEggroll/proton-ge-custom).
CachyOS reference: cachyos-11.0-20261203-nightly.

Selected for first integration build (after clean baseline):
- VKD3D bounded present waits during swapchain teardown.
- VKD3D dirty-tree version diagnostics.
- DXVK transient acquire backpressure handling.

NVIDIA descriptor heap workaround is vendored and checked but excluded from the default series until A/B validation on driver 620.85.02. Test descriptor buffers using VKD3D_CONFIG=no_descriptor_heap without changing source first. No claim of FPS gain.

GE HDR patches require related Wine changes; defer as a coherent series. GE video rework likewise requires Wine and build-system reconciliation. Avoid overlapping CachyOS HDR patches. CachyOS low-latency variants are alternative submodules, not additive flags: compare individually. CachyOS compiler policy and WinePipeWire need targeted tests. Keep upstream NTSync and NVAPI.

Run scripts/astrea-patches.sh check to validate sequential application without modifying submodule worktrees. Run apply only on a clean integration checkout after the reference build completes. The script changes component worktrees, not their gitlinks; patches are the reproducible source of those changes. Compilation and gameplay validation are still required. Do not apply while baseline compilation is active.
