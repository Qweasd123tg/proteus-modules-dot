#!/usr/bin/env bash
set -euo pipefail
D=${DEPS:?locked dependency directory}
EXTERNS=()
for name in anyhow memchr serde serde_json ureq; do
  libr=$(find "$D" -maxdepth 1 -name "lib${name}-*.rlib" -print -quit)
  [ -n "$libr" ]
  EXTERNS+=(--extern "$name=$libr")
done
RUSTC=(rustc +1.95.0 --edition=2024 -Dwarnings -L "dependency=$D")
for v in before after; do
  "${RUSTC[@]}" "${EXTERNS[@]}" --crate-name proteus_extension --cfg 'feature="http-api"' --test "$v/sdk/src/lib.rs" -o "$v/sdk-test"
  "$v/sdk-test" > "$v/stock.log"
  "${RUSTC[@]}" "${EXTERNS[@]}" --crate-name proteus_extension --cfg 'feature="http-api"' --crate-type=rlib -C opt-level=2 "$v/sdk/src/lib.rs" -o "$v/libproteus_extension.rlib"
  "${RUSTC[@]}" --extern "proteus_extension=$v/libproteus_extension.rlib" -C opt-level=2 fixture.rs -o "$v/fixture"
  "$v/fixture" "$v" > "$v/wire.ndjson" 2>"$v/allocations.txt"
done
cmp before/wire.ndjson after/wire.ndjson
