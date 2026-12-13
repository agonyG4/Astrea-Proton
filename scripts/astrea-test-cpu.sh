#!/usr/bin/env bash
# Validate CPU patch composition and native fixtures without touching sources.
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
source=${ASTREA_SOURCE_ROOT:-$root}/dxvk
base=9e57fa0b2c5b495ba1c890017d659935e5f1df65
test "$(git -C "$source" rev-parse HEAD)" = "$base"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export GIT_INDEX_FILE="$tmp/index"
git -C "$source" read-tree "$base"
for p in "$root/patches/astrea/ge/dxvk/dxvk-preserve-swapchain-on-acquire-backpressure.patch" "$root"/patches/astrea/cpu/*.patch; do
    git -C "$source" apply --cached --check --whitespace=nowarn "$p"
    git -C "$source" apply --cached --whitespace=nowarn "$p"
done
tree=$(git -C "$source" write-tree)
echo "DXVK CPU candidate tree: $tree"
for f in src/dxvk/dxvk_astrea_workers.h src/dxvk/dxvk_astrea_worker_stats.h src/util/util_math.h; do
    mkdir -p "$tmp/$(dirname "$f")"
    git -C "$source" show "$tree:$f" > "$tmp/$f"
done
unset GIT_INDEX_FILE
for t in worker-budget worker-counter-layout cs-wakeup-model; do
    "${CXX:-g++}" -std=c++17 -O2 -Wall -Wextra -Werror -pthread \
        -I"$tmp/src/dxvk" "$root/tests/astrea/$t.cpp" -o "$tmp/$t"
    timeout 60s "$tmp/$t"
    echo "PASS $t"
done
