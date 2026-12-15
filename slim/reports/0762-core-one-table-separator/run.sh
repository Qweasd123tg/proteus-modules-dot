#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source ../.proteus-toolchain/env
lab=$(pwd)
tmp=$(mktemp -d /tmp/arch162-native.XXXXXX)
cleanup() {
  [[ "$tmp" == /tmp/arch162-native.* ]] && rm -rf -- "$tmp"
}
trap cleanup EXIT
export TMPDIR="$tmp"

for variant in "$@"; do
  test "$(df -Pm "$tmp" | awk 'END {print $4}')" -ge 560
  cp "$variant"/*.rs ./probe.rs "$tmp/"
  rustc --edition=2024 -C opt-level=1 -C strip=symbols --remap-path-prefix="$tmp"=/arch162 \
      -o "$tmp/probe" "$tmp/probe.rs" >"$variant.compiler" 2>&1
  "$tmp/probe" 2>"$variant.result" | sha256sum | cut -d' ' -f1 > "$variant.wire.sha256"
  printf '%s: ' "$variant"
  cat "$variant.result" "$variant.wire.sha256"
  du -sB1 "$tmp" >> footprint.bytes
done
