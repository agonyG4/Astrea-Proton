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
