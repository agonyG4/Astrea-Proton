# P1 — CachyOS-inspired graphics compiler profiles

Reference: CachyOS/proton-cachyos tag cachyos-11.0-20261203-nightly, Makefile.in graphics optimization levels.
Comet Lake uses Skylake-derived cores; the SDK GCC 14 Linux and MinGW compilers accept -march=skylake -mtune=skylake -O3.

Profiles: baseline (upstream default), skylake-o2 (ISA/tuning), skylake-o3 (ISA/tuning and optimization level).
Scope: 64-bit Windows DXVK, DXVK-NVAPI and VKD3D-Proton. Flags follow global -O2. No changes to 32-bit code, Wine, media or GPU shader code. No fast-math.
A profile stamp triggers Meson reconfiguration on profile change.

After baseline compilation and integration checkout:
ASTREA_GRAPHICS_PROFILE=skylake-o2 scripts/astrea-build.sh proton
ASTREA_GRAPHICS_PROFILE=skylake-o3 scripts/astrea-build.sh proton

Do not run concurrent builds in the shared directory. Benchmark the three profiles separately. No measured performance gain yet; baseline remains default.
