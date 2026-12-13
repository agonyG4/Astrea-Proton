# P8 — Descriptor management

## P8.1 — Backend audit
Kaiser RTX 3060 Ti, NVIDIA 620.85.02, Vulkan 1.4.357. Host reports both EXT_descriptor_heap and EXT_descriptor_buffer feature support. DXVK selects heap when enabled in device features, descriptor buffer otherwise, then legacy sets. VKD3D has capability-dependent specialized descriptor paths. Keep the existing standard and descriptor-buffer A/B profiles: host feature availability alone does not establish the best-performing or most compatible game backend.

## P8.2–3 — Reuse and writes
The DXVK worker previously assigned a fully value-initialized Block after every processed block. Reset only the used prefixes of descriptor pointers, buffer metadata and ranges, then reset all counts. Initial block storage is zero-initialized. The producer advances counts before publishing, and the consumer clears before signaling the consume fence. Uniform buffer pointers are filled by the consumer; unsupported slots remain null. Untouched suffixes retain the initialized state. No lifetime or fence protocol changes.

## P8.4 — CopyDescriptors
Skip empty source and destination ranges before reading or decoding their handles, without advancing the opposite nonempty range. All nine specialized CopyDescriptorsSimple paths return on zero descriptor count before decoding. Multiply descriptor stride in SIZE_T to avoid premature 32-bit truncation on a 64-bit address space. Preserve copy ordering, descriptor QA, non-temporal stores and all nonempty specialized copy paths.

## P8.5 — Cache and batching review
Existing DXVK dirty-set masks skip unchanged descriptor sets; generic descriptor heap writer batches up to 32 writes; layout updates use precomputed update lists. Do not add an address-only descriptor cache because resource lifetime, descriptor encoding, null handling and reuse require validated keys. Preserve existing batching. VKD3D already specializes buffer and embedded descriptor copies for the available descriptor formats. No new vendor-specific raw encoding.

## P8.6 — Memory review
Existing DXVK descriptor heap sizing uses 4 MiB (32-bit host) or 8 MiB maximum data size with eight slices, device alignment and reserved ranges. Do not shrink those sizes without measurements: premature exhaustion can increase heap rebinding and allocation. Legacy descriptor pools and completion tracking unchanged. Existing telemetry includes descriptor heap size/count and copy worker busy time. The new optimization reduces logical writes, not allocated capacity or proven DRAM traffic.

## P8.7 — Audit
Native tests extract actual changed functions and block reset statements from composed sources. 20000 randomized descriptor range cases across four heap types, optional size arrays, empty ranges and 64-bit arithmetic passed. All nine simple-copy guards checked structurally. 10000 synthetic block reuse cases cleared 358116768 logical array bytes vs 1044480000 for full array resets (65.71% fewer), with all array slots verified zero after every reset. No GPU operation or real concurrent descriptor worker was executed in this fixture. All supported patch series compose; standard candidate passed six SDK syntax checks across x86_64 and i386. P6/P7 regression tests passed. Initial patch-generation assertion expected eight specialized variants, corrected to nine before testing. No source-tree switch, full build, actual game performance or VRAM savings claimed. Main compilation remains stopped.
