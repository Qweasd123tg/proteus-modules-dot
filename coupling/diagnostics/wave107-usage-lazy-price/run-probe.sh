#!/usr/bin/env bash
set -euo pipefail
export CARGO_PKG_VERSION=0.1.0
sdk=$(find "$DEPS" -maxdepth 1 -name 'libproteus_extension-*.rlib' -print -quit)
R=(rustc +1.95.0 --edition 2024 -Dwarnings -L "dependency=$DEPS" --extern "proteus_extension=$sdk")
for v in before after stack-before stack-after; do
  "${R[@]}" --test "$v/packages/usage/src/main.rs" -o "$v/stock"
  "$v/stock" > "$v/stock.log"
  cp fixture.rs "$v/"
  "${R[@]}" -C opt-level=3 "$v/fixture.rs" -o "$v/probe"
  "$v/probe" oracle > "$v/totals.ndjson"
done
cmp before/totals.ndjson after/totals.ndjson
cmp stack-before/totals.ndjson stack-after/totals.ndjson
