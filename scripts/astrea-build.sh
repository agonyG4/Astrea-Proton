#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
name=Astrea-Proton
case "${1:-check}" in
  check)
    git submodule status --recursive
    command -v podman >/dev/null || { echo "Missing rootless Podman" >&2; exit 1; }
    podman info --format '{{.Host.Security.Rootless}}'
    ;;
  configure|proton|redist|install)
    action="$1"
    command -v podman >/dev/null || { echo "Missing rootless Podman" >&2; exit 1; }
    profile=${ASTREA_GRAPHICS_PROFILE:-baseline}
    jobs=${ASTREA_JOBS:-6}
    case "$profile" in baseline|skylake-o2|skylake-o3) ;; *) echo "Invalid graphics profile" >&2; exit 2;; esac
    [[ "$jobs" =~ ^[1-9][0-9]*$ ]] || { echo "Invalid job count" >&2; exit 2; }
    exec make build_name="$name" enable_ccache=1 J="$jobs" ASTREA_GRAPHICS_PROFILE="$profile" "$action"
    ;;
  *) echo "Usage: $0 {check|configure|proton|redist|install}" >&2; exit 2 ;;
esac
