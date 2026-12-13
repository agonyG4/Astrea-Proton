#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
name=Astrea-Proton
action=${1:-check}
case "$action" in check|configure|prepare|proton|redist|install) ;; *) echo "Usage: $0 {check|configure|prepare|proton|redist|install}" >&2; exit 2;; esac
command -v podman >/dev/null || { echo "Missing Podman" >&2; exit 1; }
[[ "$(podman info --format '{{.Host.Security.Rootless}}')" == true ]] || { echo "Rootless Podman required" >&2; exit 1; }
if [[ "$action" == check ]]; then
    git submodule status --recursive
    exec scripts/astrea-patches.sh check
fi
profile=${ASTREA_GRAPHICS_PROFILE:-baseline}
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
if [[ "$action" != configure ]]; then
    scripts/astrea-patches.sh apply
    scripts/astrea-patches.sh verify
fi
if [[ "$action" == prepare ]]; then exit 0; fi
exec make build_name="$name" enable_ccache=1 J="$jobs" ASTREA_GRAPHICS_PROFILE="$profile" CONTAINER_ENGINE=podman ROOTLESS_CONTAINER=1 "$action"
