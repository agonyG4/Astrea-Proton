#!/usr/bin/env bash
set -euo pipefail
usage() { echo "Usage: $0 {reference|dxvk-6|dxvk-8|dxvk-12|dxvk-buffer|vkd3d-buffer} -- command [args...]" >&2; exit 2; }
(( $# >= 3 )) || usage
profile=$1; shift
[[ $1 == -- ]] || usage
shift
case "$profile" in
  reference) ;;
  dxvk-6|dxvk-8|dxvk-12|dxvk-buffer)
    if [[ -n ${DXVK_CONFIG:-} ]]; then
      echo "Existing DXVK_CONFIG; clear it for isolated A/B" >&2; exit 2
    fi
    case "$profile" in
      dxvk-buffer) export DXVK_CONFIG='dxvk.enableDescriptorHeap = False' ;;
      *) export DXVK_CONFIG="dxvk.numCompilerThreads = ${profile#dxvk-}" ;;
    esac ;;
  vkd3d-buffer)
    if [[ -n ${VKD3D_CONFIG:-} ]]; then
      echo "Existing VKD3D_CONFIG; clear it for isolated A/B" >&2; exit 2
    fi
    export VKD3D_CONFIG=no_descriptor_heap ;;
  *) usage ;;
esac
printf 'Astrea A/B: %s\n' "$profile" >&2
exec "$@"
