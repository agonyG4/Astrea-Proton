#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
source_root=$(realpath "${ASTREA_SOURCE_ROOT:-$root}")
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
base=9e1b158b072aa45e46e316b60cfac44dedeaed3b
git -C "$source_root/wine" show "$base:server/ntsync_tmp.h" > "$tmp/ntsync_tmp.h"
"${CC:-cc}" -std=c11 -O2 -Wall -Wextra -Werror -pthread \
    -I "$tmp" "$root/tests/astrea/ntsync-probe.c" -o "$tmp/ntsync-probe"
timeout 45 "$tmp/ntsync-probe"
