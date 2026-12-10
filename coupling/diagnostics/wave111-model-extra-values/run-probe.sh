#!/usr/bin/env bash
set -euo pipefail
export CARGO_PKG_VERSION=0.1.0
D=${DEPS:?locked SDK deps}
SDK=$(find "$D" -maxdepth 1 -name 'libproteus_extension-*.rlib' -print -quit)
JSON=$(find "$D" -maxdepth 1 -name 'libserde_json-*.rlib' -print -quit)
R=(rustc +1.95.0 --edition 2024 -Dwarnings -L "dependency=$D" --extern "proteus_extension=$SDK" --extern "serde_json=$JSON")
for v in before after stack-before stack-after; do
  "${R[@]}" --test "$v/packages/model/src/main.rs" -o "$v/stock"
  "$v/stock" >"$v/stock.log"
  cp fixture.rs "$v/"
  "${R[@]}" -C opt-level=3 "$v/fixture.rs" -o "$v/fixture"
  "$v/fixture" oracle | grep '^WIDGET ' >"$v/wire.ndjson"
done
cmp before/wire.ndjson after/wire.ndjson
cmp stack-before/wire.ndjson stack-after/wire.ndjson
