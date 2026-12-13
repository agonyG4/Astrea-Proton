# T6.1 — Reflex native support and failure handling

Kaiser RTX 3060 Ti exposes VK_NV_low_latency2 revision 3,
VK_NV_low_latency revision 2 and KHR_present_wait2 revision 1.
This is driver support, not evidence of Frame Warp or active game markers.

Both active DXVK and VKD3D implementations ignored vkLatencySleepNV
return status and waited for a signal even when rejected. Check success,
reserve accepted timeline value under the existing lock, and wait on
its local value. DXVK duration counts successful waits; its counter
counts accepted requests. No artificial markers or forced boost.
A successful request that never signals is outside this fix.
The VKD3D experimental low-latency profile already disables the entire
sleep implementation, so it is intentionally not patched here.
Standard and descriptor-buffer profiles retain real Reflex.
Source: https://docs.vulkan.org/refpages/latest/refpages/source/vkLatencySleepNV.html

Full compilation and game validation remain pending.
T5 previous Commit Timing binary suite: 10 passed; latest KMS and
sample-lineage changes still require recompilation.
