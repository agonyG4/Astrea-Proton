# T6.2–T6.3 — Reflex report accounting and queue ownership

Never subtract absent or reversed GPU timestamps: unsigned subtraction
produces bogus enormous latency. DXVK HUD requires a returned report,
frame ID and valid start/end. D3D11 derived GPU durations require a
nonzero ordered start/end. VKD3D validates the second query count,
bounds the loop and rejects backwards intervals. Raw markers remain
unchanged. A zero derived duration is unavailable/invalid evidence,
not measured zero latency.

Separate DXVK accepted semaphore signal value from completed sleep
count. An accepted request reserves the timeline point before dropping
the existing surface lock; completed waits update both count and time.
No extra pacing or waits, no new mutex. T6.1 VKD3D already snapshots
the accepted timeline value for wait and tracing. Preserve game
requested frame latency, OOB markers and application FPS limits.
Do not equate Reflex frame ID with KHR present ID or Wayland object ID:
https://docs.vulkan.org/refpages/latest/refpages/source/VkLatencyTimingsFrameReportNV.html

VKD3D experimental low-latency profile has its Reflex routines
disabled and remains independent. Full compile/game validation pending.
