#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
source_root="${ASTREA_SOURCE_ROOT:-$root}"
tmp="$(mktemp -d)"
trap 'rm -f -- "$tmp/probe" "$tmp/occupancy_spv.h"; rmdir -- "$tmp"' EXIT
args=()
case "${1:-}" in
    "") ;;
    --bench)
        glslangValidator -V "$root/tests/astrea/occupancy.comp" --vn occupancy_spv -o "$tmp/occupancy_spv.h"
        args=(-DASTREA_OCCUPANCY_BENCH -D_POSIX_C_SOURCE=200809L -I"$tmp")
        ;;
    *) echo "Usage: $0 [--bench]" >&2; exit 2;;
esac
"${CC:-cc}" -std=c11 -O2 -Wall -Wextra -Werror "${args[@]}" \
    -I"$source_root/vkd3d-proton/khronos/Vulkan-Headers/include" \
    "$root/tests/astrea/vulkan-occupancy-probe.c" -lvulkan -o "$tmp/probe"
timeout 30 "$tmp/probe"
