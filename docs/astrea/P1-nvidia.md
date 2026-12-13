# P1.7 — NVIDIA native library candidates

Kaiser: RTX 3060 Ti 8192 MiB, NVIDIA 620.85.02. Host has CUDA, NVML, NVENC, optical flow (both 32 and 64 bit) and OptiX (64 bit).
Valve already supplies DXVK-NVAPI, NVOFAPI and host NGX loading. Its Wine nvcuda is a placeholder; DXVK-NVAPI already dynamically loads nvml.dll when available.
First candidate: Saancreed/wine-nvml 7b34a3637c6dd8e58f7abecb5aaff0b00f2b0611, selected by CachyOS nightly 20261203. Pin submodule and NVIDIA header 620.70.06 with SHA-256. Build both PE and Unixlib into ordinary Wine paths, preserve license. Optional ASTREA_NVML=1, no global driver changes. Fresh integration checkout, initialize submodule, and build only after baseline saved; use make build_name=Astrea-Proton J=6 ASTREA_NVML=1 proton. Not yet compiled or runtime tested. Switching off requires a clean distribution artifact; existing dist files may persist.

CachyOS alternate NVAPI is 10 commits ahead of our base, includes private function tables, stubs and P-state approximations; do not replace the working upstream NVAPI/Reflex merely for these. Native NVML helps accurate monitoring, not guaranteed FPS. CUDA/NVENC/OptiX depend on separate wrappers, version-specific ABI and prefix lifecycle. Keep for subsequent integration only after NVML build and runtime validation; no claim of native CUDA/NVENC/OptiX implementation in this commit.
