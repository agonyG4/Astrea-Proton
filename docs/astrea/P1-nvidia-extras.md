# P1.7b — CUDA, NVENC/NVDEC and OptiX relays

Pinned 64-bit source revisions from CachyOS nightly 20261203:
- SveSop/nvcuda b550add4add8132d175e73daf3534902acefc694
- SveSop/nvenc 096df0b1238f4e6ccfffb92fb30e132b0a169df8
- SveSop/wine-nvoptix ea2e23341ab84bcbebbf191f7f04cac13f1ac95b

Optional build via ASTREA_NVML=1 ASTREA_NVIDIA_EXTRAS=1 after initializing the submodules and saving the baseline. Build against the same Wine tools and refresh bundled Wine headers from the pinned Wine source. Package paired fake PE/Winelib libraries under files/lib/astrea-nvidia/<module>/wine; retain license files. No replacement of the stock nvcuda placeholder and no automatic prefix mutation. 32-bit relays intentionally excluded from this first experiment.

Runtime validation requires a disposable prefix, explicit WINEDLLPATH and appropriate DLL selection. Test CUDA device enumeration and LUID, NVENC/NVDEC encode/decode, and OptiX initialization; CUDA must work before NVENC or OptiX. Native Reflex/NGX remain unchanged. Vulkan/DXR ray tracing does not require OptiX. No expected general FPS uplift from wrappers alone. This commit validates rule parsing, not actual compilation or prefix loading. Runtime wiring and package verification remain mandatory.
