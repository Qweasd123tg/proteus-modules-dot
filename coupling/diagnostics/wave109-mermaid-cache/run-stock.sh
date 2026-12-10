#!/usr/bin/env bash
set -euo pipefail
D=${DEPS:?locked dependency artifact directory}
SDK_SOURCE=${SDK_SOURCE:?exact sdk/src/lib.rs path}
EXTERNS=()
for name in anyhow memchr serde serde_json; do
  libr=$(find "$D" -maxdepth 1 -name "lib${name}-*.rlib" -print -quit)
  [ -n "$libr" ]
  EXTERNS+=(--extern "$name=$libr")
done
R=(rustc +1.95.0 --edition 2024 -Dwarnings -L "dependency=$D" "${EXTERNS[@]}")
"${R[@]}" --crate-name proteus_extension --crate-type=rlib "$SDK_SOURCE" -o libproteus_extension.rlib
for v in before after; do
  "${R[@]}" --extern proteus_extension=libproteus_extension.rlib --test "$v/packages/mermaid-render/src/main.rs" -o "$v/stock"
  "$v/stock" >"$v/stock.log"
done
