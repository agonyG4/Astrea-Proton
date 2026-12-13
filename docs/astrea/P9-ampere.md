# P9 — Ampere

## P9.1 — Hardware capability baseline

Kaiser: NVIDIA GA104 RTX 3060 Ti LHR, PCI ID 10de:2489, driver 620.85.02, Vulkan 1.4.357, 8192 MiB FB memory. Current negotiated PCIe 3.0 x16, 8 GiB BAR1. A host snapshot showed 339 MiB reserved, 1037 MiB used and 6818 MiB free; dynamic values, not game budget. Vulkan subgroup size/min/max all 32; maxComputeSharedMemorySize 49152 bytes, maxComputeWorkGroupInvocations 1024. Dedicated transfer family exposes 2 queues, compute-only (relative to graphics) family 8, graphics+compute family 16. All three report 1x1x1 transfer granularity. Queue counts are logical Vulkan queues, not physical engines or guaranteed parallelism.

Host advertises descriptor heap and buffer, memory priority, pageable device-local memory, DGC, FP16, INT8, synchronization2, timeline semaphores, buffer device address, ray query/pipeline and acceleration structure. Resource heap max 32 MiB, reserved range 96768 bytes, sampler heap max 128 KiB. Descriptor buffer alignment 64 bytes, UBO descriptor 8 bytes, robust storage descriptor 16 bytes. Profiles JSON omits some NVIDIA-specific structs, including SM count, so those are unknown in the collector even when an extension is listed. No inference of enabled logical-device features or actual engine occupancy from physical-device advertisement.

scripts/astrea-gpu-caps.py uses vulkaninfo Profiles JSON in a temporary directory, explicitly selects one enumeration index, retains PCI identity and reports absent fields as null rather than false. Supports supplied profile JSON; index is unknown for supplied files. Verified actual GPU0 and GPU1 (llvmpipe, subgroup 8) separately, three parser unit tests. No driver or system changes.

### Existing NVIDIA policy
- DXVK enables compute mip generation on NVIDIA and retains resolve-format workaround. Pre-560.28.3 render-pass clear workaround and pre-580 integer conversion workaround already version-gated. Native raw access chains are feature-gated. AMD-specific descriptor-byte-offset and BDA CBV choices must not be copied blindly to NVIDIA.
- VKD3D already recognizes NVIDIA fast concurrent transfer queues and uses GENERAL for depth/stencil where applicable. Existing compression-control exclusion, floating-point denormal workarounds and scratch-pool DGC sizing are intentional; no blanket SKIP_DRIVER_WORKAROUNDS or precision changes.
- P4 ReBAR promotion and P5 scratch cache profiles remain optional; capability presence is not proof of performance. Keep descriptor backend A/B from P1 and P8. P9.1 changes diagnostics only.

Next: P9.2 transfer/upload policy and PCIe contention; P9.3 shader and subgroup paths; P9.4 DGC and indirect work; P9.5 allocation/residency on Ampere; P9.6 NVIDIA extension and workaround audit; P9.7 regression audit. P10 covers ray tracing and async compute, P11 latency. Full build remains stopped; no game benchmark or FPS claim.

## P9.2 — Transfer accounting
Replace endpoint addition with subtraction-based overlap checks for buffer writes, handling empty ranges and avoiding unsigned overflow. Preserve image overlap logic and conservative mixed-operation hazard decisions. Return the maximum of the driver-observed value and the atomic cached value observed during a successful timeline query/CAS; no change to semaphore signals or GPU waits. This can avoid reporting an obsolete incomplete result under concurrent advancement. No new upload size, ReBAR promotion or transfer queue policy: the upstream NVIDIA concurrent-transfer path is already selected by capability.

## P9.3 — Shader audit
Ampere exposes fixed subgroup width 32; retain existing feature-gated SPIR-V options, float-control workarounds and shader precision. Do not force lower precision or change wave semantics. Register pressure, spills, cache behavior and shader compilation belong to the new P14 profiling/compiler investigation.

## P9.4 — DGC
Use VkDeviceSize before multiplication of command count by the DGC stride in the three stream-size sites. Check the boolean scratch-allocation return as a boolean rather than FAILED(HRESULT); failure now exits the existing error branch. Preserve Vulkan DGC preprocess alignment as VkDeviceSize. Existing implicit/explicit preprocess selection, indirect command batching and dependencies remain unchanged.

## P9.5 — Scratch allocation
Validate nonzero power-of-two alignment, guard overflow before rounding, use align64 on both architectures and subtraction-based capacity checks. Retain existing memory-type filtering and allocation/retirement policies. These are arithmetic correctness fixes, not demonstrated residency improvements.

## P9.6 — NVIDIA extension and workaround review
The driver advertises VK_NV_compute_occupancy_priority; the pinned Vulkan headers expose its types and command, but the DXVK/VKD3D implementation does not currently use it. Extension advertisement alone does not establish feature enablement. Investigate feature negotiation, command-buffer state, throttling and actual overlapping graphics/compute traces in P10 before proposing a default. Reference: https://docs.vulkan.org/refpages/latest/refpages/source/VK_NV_compute_occupancy_priority.html . Preserve NVIDIA-specific shader denormal, format, compression, memory clearing, scratch sizing and queue selection decisions. No blanket driver workaround bypass.

## P9.7 — Validation
Native extracted-function fixture under UBSan: 500000 overlap cases including unsigned endpoint overflow and zero sizes, 100000 scratch reuse/rejection cases against a 128-bit reference. DGC boolean check and three widened products verified structurally; not an injected failure in an actual command-list execution. Standard candidate passed four SDK syntax checks (memory.c and command.c, 32 and 64 bits), all supported series compose. Descriptor, submission-ring, transfer-worker, VRAM and GPU capability regression tests passed. No runtime GPU test or FPS claim. The transfer semaphore return adjustment is reviewed statically; the native fixture does not exercise driver timeline waits. No full build restarted.

## Expanded roadmap after P13
P10: RT and async compute; include occupancy-priority capability negotiation and controlled overlap experiments.
P11: Frame pacing and Reflex.
P12: Typhon integration.
P13: Complete build and comparative validation, preserve reference distribution and capture cold/warm runs.
P14: DXIL-to-SPIR-V optimizer with shader profiling and correctness gates.
P15: GPU barrier optimization with hazard tracking and capture validation.
P16: Descriptor access patterns and heap/buffer A/B by driver and game.
P17: Pipeline cache and binary lifecycle.
P18: GPU memory locality and residency.
P19: ExecuteIndirect/DGC profiling and batching.
P20: NVAPI, Streamline and CUDA interop audit.
P21: Render pass optimization.
P22: GPU workload scheduling.
P23: Evidence-based per-game and driver policy.
P24: Windows/Linux parity measurement, using matched workloads and settings.

The additional stages are research hypotheses, not promised gains. P13 is a gate before extending the patch stack further. No driver update or host configuration change.
