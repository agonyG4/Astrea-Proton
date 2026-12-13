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
    exec make build_name="$name" enable_ccache=1 "$action"
    ;;
  *) echo "Usage: $0 {check|configure|proton|redist|install}" >&2; exit 2 ;;
esac
