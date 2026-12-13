# T4.3 — Adaptive presentation compatibility

DXVK already avoids a present-wait fallback if a timed target was handled.
VKD3D already skips the CPU limiter on timed presents and the GE patch
bounds teardown waits. Preserve these semantics and app frame-latency limits.

Concrete DXVK defect: device-wide v2 support was used for VkPresentId2KHR
and vkWaitForPresent2KHR selection even though swapchain flags depend on
surface capabilities. Vulkan valid usage 10822 and 10816 require the actual
surface support and swapchain flag, respectively. Derive v2 state from
the successful create flags, require matching ID2 for wait2, use only a
valid legacy ID/wait pair otherwise, clear state on teardown. Device
feature preference remains unchanged; no new waits, threads or caps.

Patch checked on integrated series and latest P1 snapshot. Extracted
assignment block passed all 16 combinations; full DXVK compile and live
Wine swapchain recreation remain pending. No claim of FPS or latency gain.
Typhon VRR cadence suite after stable-low default: 86 tests passed.
