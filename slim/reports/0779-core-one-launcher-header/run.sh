#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
lab=$(pwd)
legacy=$(realpath ../arch156-core/probe.py)
tmp=$(mktemp -d /tmp/arch165-native.XXXXXX)
cleanup() {
  [[ "$tmp" == /tmp/arch165-native.* ]] && rm -rf -- "$tmp"
}
trap cleanup EXIT
export TMPDIR="$tmp"
export PYTHONHASHSEED=0
export PYTHONDONTWRITEBYTECODE=1
for v in "$@"; do
    test "$(df -Pm "$tmp" | awk 'END {print $4}')" -ge 500
    python3 -B shim_probe.py "$v" >"$v.shims"
    python3 -B "$v/scripts/test_install_staging.py" > "$v.tests" 2>&1
    (
      cd "$tmp"
      python3 -B "$legacy" "$lab/$v" /bin/sh /bin/bash
    ) 2>"$v.legacy" | sha256sum | cut -d' ' -f1 >"$v.legacy.sha256"
    printf '%s: ' "$v"
    cat "$v.shims" "$v.legacy" "$v.legacy.sha256"
    grep -E '^Ran |^OK' "$v.tests"
done
