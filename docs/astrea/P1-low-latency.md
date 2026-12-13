# P1.4 — Low-latency candidate

Source: netborg-afps/vkd3d-low-latency at a578981e184166d0f151c12f373eb2e735a10d7e, selected by CachyOS nightly 20261203.
Base: Valve-pinned VKD3D-Proton 0959f0e49d67d28d02f3dcc529435dfbeefb5d1c.
The binary-capable patch is a complete diff between those revisions; its application to an isolated index produced the exact upstream candidate tree. It does not update gitlinks.

This is an experimental alternative to the existing GE VKD3D series, not a default patch. It adds CPU/GPU predictive pacing, timeline mapping, waitable DXGI support and a software Reflex path. It replaces parts of the NVIDIA-native latency implementation, so native boost semantics and latency marker/timing behavior need verification. The candidate may reduce CPU overlap for waitable swapchains and requires specific Reflex markers. No VRR pacing mode is implemented in this DX12 revision according to its README.

After the baseline completes, use a clean VKD3D checkout at the pinned base and run:
    git -C vkd3d-proton apply --check ../patches/astrea/experimental/vkd3d-low-latency.patch
    git -C vkd3d-proton apply ../patches/astrea/experimental/vkd3d-low-latency.patch

Do not stack with GE VKD3D patches until conflicts and semantics have been reconciled. Reuse the single build directory only after saving the reference package. Test native Reflex off/on/boost against candidate pacing at identical graphics settings, in CPU-bound and GPU-bound scenes; record throughput, render latency, frame-time percentiles and visual stability. Render latency is not input-to-photon latency. Keep only measured improvements.

DXVK Low Latency f1a4d403e79d2634ede3739cd412cf6f5241a566 diverges from Valve's pinned DXVK (111 ahead, 219 behind as reported by GitHub compare). Do not replace current DXVK with this older divergent fork; investigate porting timing calibration, GPU progress and predictive pacing selectively.
