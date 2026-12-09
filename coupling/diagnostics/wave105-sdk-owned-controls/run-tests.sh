#!/usr/bin/env bash
set -euo pipefail
VARIANT=${1:?variant dir}
OWNERSHIP=${2:?before|after}
D=${DEPS:?locked same-toolchain dependency dir}
EXTERNS=()
for name in anyhow memchr serde serde_json ureq; do
  libr=$(find "$D" -maxdepth 1 -name "lib${name}-*.rlib" -print -quit)
  [ -n "$libr" ]
  EXTERNS+=(--extern "$name=$libr")
done
RUSTC=(rustc +1.95.0 --edition=2024 -Dwarnings -L "dependency=$D")
"${RUSTC[@]}" "${EXTERNS[@]}" --crate-name proteus_extension --cfg 'feature="http-api"' --test "$VARIANT/sdk/src/lib.rs" -o "$VARIANT/sdk-test"
"$VARIANT/sdk-test" > "$VARIANT/stock.log"
"${RUSTC[@]}" "${EXTERNS[@]}" --crate-name proteus_extension --cfg 'feature="http-api"' --crate-type=rlib -C opt-level=2 "$VARIANT/sdk/src/lib.rs" -o "$VARIANT/libproteus_extension.rlib"
"${RUSTC[@]}" --extern "proteus_extension=$VARIANT/libproteus_extension.rlib" -C opt-level=2 fixture.rs -o "$VARIANT/fixture"
"$VARIANT/fixture" oracle > "$VARIANT/wire.ndjson"
"$VARIANT/fixture" allocations "$OWNERSHIP" > "$VARIANT/allocations.txt"
