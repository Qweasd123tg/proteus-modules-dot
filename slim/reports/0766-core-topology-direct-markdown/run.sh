#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source ../.proteus-toolchain/env
tmp=$(mktemp -d /tmp/arch163-native.XXXXXX)
cleanup() {
  [[ "$tmp" == /tmp/arch163-native.* ]] && rm -rf -- "$tmp"
}
trap cleanup EXIT
export TMPDIR="$tmp"

for variant in "$@"; do
  test "$(df -Pm "$tmp" | awk 'END {print $4}')" -ge 540
  cp "$variant"/*.rs ./probe.rs "$tmp/"
  rustc --edition=2024 -C opt-level=1 -C strip=symbols --remap-path-prefix="$tmp"=/arch163 \
      -o "$tmp/probe" "$tmp/probe.rs" >"$variant.compiler" 2>&1
  "$tmp/probe" 2>"$variant.alloc" | sha256sum | cut -d' ' -f1 > "$variant.wire.sha256"
  rustc --edition=2024 --test -C opt-level=1 -C strip=symbols --remap-path-prefix="$tmp"=/arch163 \
      -o "$tmp/tester" "$tmp/probe.rs" >"$variant.test-compiler" 2>&1
  "$tmp/tester" --test-threads=1 >"$variant.tests"
  printf '%s: ' "$variant"
  tail -n 1 "$variant.alloc"
  cat "$variant.wire.sha256"
  grep '^test result:' "$variant.tests"
  du -sB1 "$tmp" >> footprint.bytes
done
