#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
name=Astrea-Proton
export ASTREA_SOURCE_ROOT="$PWD"
action=${1:-check}
case "$action" in check|configure|prepare|restore|proton|redist|install) ;; *) echo "Usage: $0 {check|configure|prepare|restore|proton|redist|install}" >&2; exit 2;; esac
command -v podman >/dev/null || { echo "Missing Podman" >&2; exit 1; }
[[ "$(podman info --format '{{.Host.Security.Rootless}}')" == true ]] || { echo "Rootless Podman required" >&2; exit 1; }
if [[ "$action" == check ]]; then
    git submodule status --recursive
    exec scripts/astrea-patches.sh check
fi
nvml=${ASTREA_NVML:-0}
extras=${ASTREA_NVIDIA_EXTRAS:-0}
case "$nvml:$extras" in 0:0|1:0|1:1) ;; *) echo "Invalid NVIDIA wrapper combination" >&2; exit 2;; esac
profile=${ASTREA_GRAPHICS_PROFILE:-baseline}
wine_cpu=${ASTREA_WINE_CPU_PROFILE:-baseline}
case "$wine_cpu" in baseline|skylake-tune) ;; *) echo "Invalid Wine CPU profile" >&2; exit 2;; esac
lto=${ASTREA_LTO:-off}
case "$lto" in off|dxvk|dxvk-nvapi|vkd3d-proton|all) ;; *) echo "Invalid LTO profile" >&2; exit 2;; esac
jobs=${ASTREA_JOBS:-6}
case "$profile" in baseline|skylake-o2|skylake-o3) ;; *) echo "Invalid graphics profile" >&2; exit 2;; esac
[[ "$jobs" =~ ^[1-9][0-9]*$ ]] || { echo "Invalid job count" >&2; exit 2; }
mkdir -p "build/build-$name"
exec 9>"build/build-$name/.astrea-build.lock"
flock -n 9 || { echo "Another Astrea build owns this directory" >&2; exit 1; }
# Also guard against the original upstream build started before locking existed.
for id in $(podman ps -q); do
    mounts=$(podman inspect --format '{{range .Mounts}}{{println .Source}}{{end}}' "$id")
    if grep -Fxq "$PWD/build/build-$name" <<< "$mounts"; then
        echo "An existing SDK container is using this build directory" >&2; exit 1
    fi
done
if [[ "$action" == restore ]]; then
    scripts/astrea-patches.sh restore
    ASTREA_PATCH_PROFILE=baseline ASTREA_PIPEWIRE=0 scripts/astrea-patches.sh verify
    exit 0
fi
# Do not silently retain optional NVIDIA files in a reused distribution.
dist="build/build-$name/dist/files/lib"
if [[ "$nvml" == 0 && ( -e "$dist/wine/x86_64-windows/nvml.dll" || -e "$dist/wine/x86_64-unix/nvml.so" ) ]]; then
    echo "Existing NVML artifacts: preserve or clean dist before changing this option" >&2; exit 1
fi
if [[ "$extras" == 0 && -d "$dist/astrea-nvidia" ]]; then
    echo "Existing NVIDIA relay artifacts: preserve or clean dist before changing this option" >&2; exit 1
fi
if [[ "$action" != configure ]]; then
    scripts/astrea-patches.sh apply
    scripts/astrea-patches.sh verify
fi
if [[ "$action" == prepare ]]; then exit 0; fi
exec make build_name="$name" enable_ccache=1 J="$jobs" ASTREA_GRAPHICS_PROFILE="$profile" ASTREA_WINE_CPU_PROFILE="$wine_cpu" ASTREA_LTO="$lto" ASTREA_NVML="$nvml" ASTREA_NVIDIA_EXTRAS="$extras" CONTAINER_ENGINE=podman ROOTLESS_CONTAINER=1 "$action"
