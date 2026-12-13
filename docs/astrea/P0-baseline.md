# P0 — Kaiser reference baseline

Target: Intel Core i5-10400F (6C/12T, AVX2), NVIDIA RTX 3060 Ti (GA104, 8 GiB), 16 GiB DDR4, PCIe 3.0 x16, CachyOS and Typhon. Preserve visual quality and prioritize this system over universal tuning.

## Provenance

Valve experimental_11.0: 9b2d233cff80aa4070bcd0b75eb784bee7d691e4.
Keep upstream-pinned component revisions and compiler defaults unchanged for the initial baseline.
SDK image is selected by upstream Makefile.in. Build through rootless Podman and enable the existing ccache integration.
Use the same build name Astrea-Proton for every iteration to reuse build/build-Astrea-Proton.
No global compiler flags, driver changes, prefix modifications or runtime optimization in P0.

## Build procedure

1. Install Podman and ccache using the distribution's package manager; verify rootless Podman with podman info.
2. Run git submodule update --init --recursive.
3. Run scripts/astrea-build.sh check, then scripts/astrea-build.sh configure.
4. Run scripts/astrea-build.sh redist to build the reference distribution. Install explicitly with scripts/astrea-build.sh install.

## Benchmark protocol

Use Cyberpunk 2077 as the initial DX12 workload. Compare the upstream Experimental runtime against the Astrea baseline and subsequent isolated patches.
Record game version, runtime and driver revisions, graphics settings, resolution, DLSS and RT state, kernel, compositor, clock/power settings, cache state and background memory load.
Use at least three repeat runs per configuration, alternating order where possible. Separate first-run shader compilation from warm-cache results.
Record FPS, median/p95/p99/p99.9 frame time, VRAM budget/usage, RAM and zram activity, CPU/GPU utilization, and PCIe transfer counters when available.
Use identical scenes and visual validation; reject crashes, corruption, latency regressions and results within run-to-run noise.
Use separate test prefixes when practical; do not delete existing caches or saves.
MangoHud provides frame timing; perf and Vulkan/VKD3D instrumentation are separate diagnostic runs to avoid profiling overhead in performance comparisons.
