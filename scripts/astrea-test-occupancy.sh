#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
source_root="${ASTREA_SOURCE_ROOT:-$root}"
tmp="$(mktemp -d)"
trap 'rm -f -- "$tmp/probe"; rmdir -- "$tmp"' EXIT
"${CC:-cc}" -std=c11 -O2 -Wall -Wextra -Werror \
    -I"$source_root/vkd3d-proton/khronos/Vulkan-Headers/include" \
    "$root/tests/astrea/vulkan-occupancy-probe.c" -lvulkan -o "$tmp/probe"
timeout 30 "$tmp/probe"
