# T4.4 — Focus, fullscreen and swapchain drain

DXVK presentation worker could wait indefinitely on a withdrawn surface
while swapchain destruction waits for its queue to drain. Match the GE
VKD3D bounded-wait approach: a 100 ms timeout, retry while not draining,
skip pacing and timing feedback for cancelled waits. Preserve frame IDs,
GPU completion handshake, present fences, resource lifetimes and device
idle fallback. Existing target-time sleeps are bounded by the upstream
500 ms guard; an in-progress target sleep is not interrupted here.
This fixes a software wait cycle, not a promise that a defective driver
or unsignalled GPU fence can never hang.

Applied after T4.3; exact extracted wait loop passed six mock cases
(v1/v2, normal retry, drain during timeout, already draining).
Full DXVK compilation and live Wine Alt+Tab/minimize/restore still pending.
Typhon cadence tests cover owner switch, same-owner latch and output reset.
