# T6.5 — Review

Diagnose rejected Reflex mode configuration, and suppress repeated
identical sleep-failure warnings until recovery. Do not claim accepted
mode from the requested setting; preserve requested state and existing
recreation behavior. No new waits or locks. Vulkan explicitly permits
concurrent latency-mode calls except destruction and expects one sleep
before input sampling per present. Do not move this call to Typhon.
https://docs.vulkan.org/refpages/latest/refpages/source/vkSetLatencySleepModeNV.html
https://docs.vulkan.org/refpages/latest/refpages/source/vkLatencySleepNV.html

Exact updated DXVK and VKD3D sleep functions compiled on host with
mock driver dispatch; assertions passed on rejection, accepted values,
success recovery, DXVK failed wait accounting, warning suppression,
and absent VKD3D swapchain. This is not a full Wine/DXVK build.
The standard and descriptor-buffer profiles retain Reflex; the
experimental low-latency profile still disables its VKD3D sleep.
Native target timing analysis is not input-to-photon measurement.
Full integrated compilation and physical game qualification pending.

T5 review follow-up: 10 binary Commit Timing tests passed; exact
sample test passed. Old synthetic direct FIFO fixture lacked published
sample identity; corrected by Typhon 76b4bdf1, full retest pending.
