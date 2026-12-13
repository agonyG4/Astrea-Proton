#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -f -- "$tmp/probe"; rmdir -- "$tmp"' EXIT
"${CC:-cc}" -std=c11 -O2 -Wall -Wextra -Werror \
    "$root/tests/astrea/pacing-sleep-probe.c" -o "$tmp/probe"
timeout 40 "$tmp/probe"
