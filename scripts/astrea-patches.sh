#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
mode=${1:-check}
case "$mode" in check|apply) ;; *) echo "Usage: $0 {check|apply}" >&2; exit 2;; esac
check_component() {
    local component=$1 expected=$2; shift 2
    test "$(git -C "$root/$component" rev-parse HEAD)" = "$expected" || { echo "$component: unexpected base" >&2; return 1; }
    local index
    index=$(mktemp)
    rm -- "$index"
    (
      trap 'rm -f -- "$index"' EXIT
      export GIT_INDEX_FILE="$index"
      git -C "$root/$component" read-tree "$expected"
      for p in "$@"; do
        git -C "$root/$component" apply --cached --check "$root/$p"
        git -C "$root/$component" apply --cached "$root/$p"
        printf 'Verified %s\n' "$p"
      done
    )
}
vkd=(patches/astrea/ge/vkd3d-proton/0001-vkd3d-bound-present-waits-during-swapchain-drain.patch patches/astrea/ge/vkd3d-proton/0003-vkd3d-print-the-version-string-of-dirty-tree-builds.patch)
dxvk=(patches/astrea/ge/dxvk/dxvk-preserve-swapchain-on-acquire-backpressure.patch)
check_component vkd3d-proton 0959f0e49d67d28d02f3dcc529435dfbeefb5d1c "${vkd[@]}"
check_component dxvk 9e57fa0b2c5b495ba1c890017d659935e5f1df65 "${dxvk[@]}"
check_component vkd3d-proton 0959f0e49d67d28d02f3dcc529435dfbeefb5d1c "${vkd[@]}" patches/astrea/ge/vkd3d-proton/0006-vkd3d-disable-descriptor-heap-on-nvidia.patch
if [[ "$mode" == apply ]]; then
  for c in vkd3d-proton dxvk; do
    test -z "$(git -C "$root/$c" status --porcelain)" || { echo "$c is not clean; refusing to apply" >&2; exit 1; }
  done
  for p in "${vkd[@]}"; do git -C "$root/vkd3d-proton" apply "$root/$p"; done
  for p in "${dxvk[@]}"; do git -C "$root/dxvk" apply "$root/$p"; done
fi
