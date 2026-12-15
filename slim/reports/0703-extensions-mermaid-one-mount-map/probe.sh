#!/bin/bash
set -euo pipefail
# First build the workspace extension in CARGO_TARGET_DIR. Uses its locked deps.
: "${CARGO_TARGET_DIR:?}" "${OUT:?}"
here="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$OUT"
mapfile -t deps < <(find "$CARGO_TARGET_DIR/debug" -name 'lib*.rlib' -printf '%h\n'|sort -u)
args=()
for d in "${deps[@]}";do args+=(-L "dependency=$d");done
for crate in anyhow serde_json;do
  mapfile -t libs < <(find "$CARGO_TARGET_DIR/debug" -name "lib$crate-*.rlib")
  [[ "${#libs[@]}" == 1 ]] || { echo "Expected one $crate version in target" >&2;exit 2; }
  args+=(--extern "$crate=${libs[0]}")
done
for tree in "$@";do
  export CACHE_SRC="$(realpath "$tree/packages/mermaid-render/src/cache.rs")"
  for name in measure trace;do
    exe="$OUT/$(basename "$tree")-$name"
    rustc --edition=2024 -O "$here/$name.rs" "${args[@]}" -o "$exe"
    "$exe" > "$exe.txt"
  done
done
