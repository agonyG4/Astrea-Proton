#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
sources=${ASTREA_SOURCE_ROOT:-$root}
mode=${1:-check}
profile=${ASTREA_PATCH_PROFILE:-standard}
audio=${ASTREA_PIPEWIRE:-0}
case "$mode" in check|apply|verify|restore) ;; *) echo "Usage: $0 {check|apply|verify|restore}" >&2; exit 2;; esac
case "$profile" in baseline|standard|low-latency|descriptor-buffer) ;; *) echo "Invalid patch profile" >&2; exit 2;; esac
case "$audio" in 0|1) ;; *) echo "Invalid ASTREA_PIPEWIRE" >&2; exit 2;; esac
if [[ "$profile" == baseline && "$audio" == 1 ]]; then echo "Baseline cannot include PipeWire candidate" >&2; exit 2; fi
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
components=(wine dxvk vkd3d-proton)
declare -A base expected actual
base[wine]=9e1b158b072aa45e46e316b60cfac44dedeaed3b
base[dxvk]=9e57fa0b2c5b495ba1c890017d659935e5f1df65
base[vkd3d-proton]=0959f0e49d67d28d02f3dcc529435dfbeefb5d1c
vkd=(patches/astrea/ge/vkd3d-proton/0001-vkd3d-bound-present-waits-during-swapchain-drain.patch patches/astrea/ge/vkd3d-proton/0003-vkd3d-print-the-version-string-of-dirty-tree-builds.patch patches/astrea/experimental/latency/0002-vkd3d-reflex-sleep-result.patch patches/astrea/experimental/latency/0004-vkd3d-reflex-report-accounting.patch patches/astrea/experimental/latency/0006-vkd3d-reflex-failure-diagnostics.patch)
descriptor=patches/astrea/ge/vkd3d-proton/0006-vkd3d-disable-descriptor-heap-on-nvidia.patch
low=patches/astrea/experimental/vkd3d-low-latency.patch
vkdtelemetry=patches/astrea/telemetry/0002-vkd3d-queue-snapshots.patch
vkdmemory=patches/astrea/telemetry/0004-vkd3d-memory-budget.patch
vkdvram=(patches/astrea/vram/0001-vkd3d-smaller-chunk-oom-retry.patch patches/astrea/vram/0002-vkd3d-best-fit.patch patches/astrea/vram/0004-vkd3d-rebar-profile.patch patches/astrea/ram/0003-vkd3d-idle-scratch-profile.patch patches/astrea/ram/0006-vkd3d-transfer-metadata-reclaim.patch patches/astrea/ram/0007-vkd3d-transfer-shutdown-audit.patch patches/astrea/submission/0003-vkd3d-ring-submissions.patch patches/astrea/descriptors/0002-vkd3d-skip-empty-descriptor-copies.patch patches/astrea/ampere/0001-vkd3d-transfer-range-accounting.patch patches/astrea/ampere/0002-vkd3d-dgc-scratch-bounds.patch patches/astrea/rt/0001-vkd3d-rtas-batch-safety.patch patches/astrea/rt/0002-vkd3d-rtas-memory-bounds.patch patches/astrea/pacing/0004-vkd3d-frame-rate-bounds.patch)
dxvk=(patches/astrea/ge/dxvk/dxvk-preserve-swapchain-on-acquire-backpressure.patch patches/astrea/cpu/0001-dxvk-topology-workers.patch patches/astrea/cpu/0002-dxvk-relaxed-worker-statistics.patch patches/astrea/cpu/0003-dxvk-worker-counter-cache-lines.patch patches/astrea/cpu/0004-dxvk-cs-coalesce-wakeups.patch patches/astrea/telemetry/0001-dxvk-counter-snapshots.patch patches/astrea/telemetry/0003-dxvk-memory-budget.patch patches/astrea/vram/0003-dxvk-refresh-stale-budget.patch patches/astrea/vram/0005-dxvk-initial-memory-priority.patch patches/astrea/vram/0006-dxvk-eviction-headroom.patch patches/astrea/vram/0007-dxvk-budget-recovery-audit.patch patches/astrea/ram/0001-dxvk-reclaim-idle-partial-cache.patch patches/astrea/ram/0002-dxvk-upload-inflight-profile.patch patches/astrea/sync/0001-dxvk-read-before-cas.patch patches/astrea/sync/0002-dxvk-lock-memory-order.patch patches/astrea/sync/0003-dxvk-separate-queue-wakeups.patch patches/astrea/sync/0004-dxvk-guard-move-ownership.patch patches/astrea/submission/0001-dxvk-commit-accepted-timelines.patch patches/astrea/submission/0002-dxvk-worker-error-idle.patch patches/astrea/submission/0004-dxvk-deduplicate-signals.patch patches/astrea/descriptors/0001-dxvk-reset-used-descriptor-prefix.patch patches/astrea/experimental/wayland/0004-dxvk-swapchain-present-capabilities.patch patches/astrea/experimental/wayland/0005-dxvk-interrupt-present-wait-on-drain.patch patches/astrea/experimental/wayland/0006-dxvk-retire-swapchain-timing-state.patch patches/astrea/experimental/latency/0001-dxvk-reflex-sleep-result.patch patches/astrea/experimental/latency/0003-dxvk-reflex-report-accounting.patch patches/astrea/experimental/latency/0005-dxvk-reflex-failure-diagnostics.patch patches/astrea/pacing/0003-dxvk-pacing-timestamp-bounds.patch)
wine=(patches/astrea/experimental/wayland/0001-pointer-constraint-commit.patch patches/astrea/experimental/wayland/0002-steam-app-id.patch patches/astrea/experimental/wayland/0003-typhon-game-content-and-native-preference.patch patches/astrea/experimental/media/0001-rtworkq-release-completed-items.patch patches/astrea/experimental/media/0002-winedmo-worker-safe-logging.patch)
pipewire=patches/astrea/experimental/wine-pipewire-audio.patch
tree_for() {
    local c=$1; shift
    local index="$tmp/$c-index"
    rm -f -- "$index"
    GIT_INDEX_FILE="$index" git -C "$sources/$c" read-tree "${base[$c]}"
    local p
    for p in "$@"; do
        GIT_INDEX_FILE="$index" git -C "$sources/$c" apply --cached --check --whitespace=nowarn "$root/$p"
        GIT_INDEX_FILE="$index" git -C "$sources/$c" apply --cached --whitespace=nowarn "$root/$p"
        printf 'Checked %s\n' "$p" >&2
    done
    GIT_INDEX_FILE="$index" git -C "$sources/$c" write-tree
}
for c in "${components[@]}"; do
    test "$(git -C "$sources/$c" rev-parse HEAD)" = "${base[$c]}" || { echo "$c: unexpected HEAD" >&2; exit 1; }
done
if [[ "$mode" == check ]]; then
    tree_for wine "${wine[@]}" "$pipewire"
    tree_for dxvk "${dxvk[@]}"
    tree_for vkd3d-proton "${vkd[@]}" "$vkdtelemetry" "$vkdmemory" "${vkdvram[@]}"
    tree_for vkd3d-proton "${vkd[@]}" "$descriptor" "$vkdtelemetry" "$vkdmemory" "${vkdvram[@]}"
    tree_for vkd3d-proton "$low" "$vkdtelemetry" "$vkdmemory" "${vkdvram[@]}"
    echo "All supported series checked independently; no source changes."
    exit 0
fi
if [[ "$profile" == baseline ]]; then
    for c in "${components[@]}"; do expected[$c]=$(tree_for "$c"); done
else
    if [[ "$audio" == 1 ]]; then wine+=("$pipewire"); fi
    expected[wine]=$(tree_for wine "${wine[@]}")
    expected[dxvk]=$(tree_for dxvk "${dxvk[@]}")
    case "$profile" in
        standard) expected[vkd3d-proton]=$(tree_for vkd3d-proton "${vkd[@]}" "$vkdtelemetry" "$vkdmemory" "${vkdvram[@]}");;
        descriptor-buffer) expected[vkd3d-proton]=$(tree_for vkd3d-proton "${vkd[@]}" "$descriptor" "$vkdtelemetry" "$vkdmemory" "${vkdvram[@]}");;
        low-latency) expected[vkd3d-proton]=$(tree_for vkd3d-proton "$low" "$vkdtelemetry" "$vkdmemory" "${vkdvram[@]}");;
    esac
fi
# Preflight every component before writing any source. Capture untracked files
# in a private index, never stage anything in the user's actual Git index.
for c in "${components[@]}"; do
    git -C "$sources/$c" diff --cached --quiet HEAD || { echo "$c: real index has staged edits" >&2; exit 1; }
    idx="$tmp/$c-actual"
    GIT_INDEX_FILE="$idx" git -C "$sources/$c" read-tree "${base[$c]}"
    GIT_INDEX_FILE="$idx" git -C "$sources/$c" add -A -- .
    actual[$c]=$(GIT_INDEX_FILE="$idx" git -C "$sources/$c" write-tree)
    original=$(git -C "$sources/$c" rev-parse "${base[$c]}^{tree}")
    if [[ "$mode" == restore ]]; then
        if [[ "${actual[$c]}" != "$original" && "${actual[$c]}" != "${expected[$c]}" ]]; then
            echo "$c: unexpected working tree; refusing to restore" >&2; exit 1
        fi
        expected[$c]=$original
    fi
    if [[ "${actual[$c]}" == "${expected[$c]}" ]]; then
        continue
    fi
    if [[ "$mode" == verify || ( "$mode" == apply && "${actual[$c]}" != "$original" ) ]]; then
        echo "$c: unexpected working tree; refusing to overwrite changes or switch profiles" >&2; exit 1
    fi
    git -C "$sources/$c" diff --binary "${actual[$c]}" "${expected[$c]}" > "$tmp/$c.patch"
    git -C "$sources/$c" apply --check --whitespace=nowarn "$tmp/$c.patch"
done
for c in "${components[@]}"; do
    if [[ "${actual[$c]}" != "${expected[$c]}" ]]; then
        git -C "$sources/$c" apply --whitespace=nowarn "$tmp/$c.patch"
    fi
    printf '%s %s\n' "$c" "${expected[$c]}"
done
