#!/usr/bin/env bash
set -euo pipefail
export CARGO_PKG_VERSION=0.1.0
D=${DEPS:?locked SDK dependencies}
SDK=$(find "$D" -maxdepth 1 -name 'libproteus_extension-*.rlib' -print -quit)
JSON=$(find "$D" -maxdepth 1 -name 'libserde_json-*.rlib' -print -quit)
R=(rustc +1.95.0 --edition 2024 -Dwarnings -L "dependency=$D" --extern "proteus_extension=$SDK" --extern "serde_json=$JSON")
for v in before after stack-before stack-after; do
  "${R[@]}" -A dangling-pointers-from-temporaries --test "$v/packages/files/src/main.rs" -o "$v/stock"
  "$v/stock" >"$v/stock.log"
  cp paths-fixture.rs "$v/"
  rustc +1.95.0 --edition 2024 -Dwarnings -C opt-level=3 "$v/paths-fixture.rs" -o "$v/paths-fixture"
  "$v/paths-fixture" oracle >"$v/paths.tsv"
  "$v/paths-fixture" counts "${v#stack-}" >"$v/allocations.txt"
  mkdir -p "$v/panel-fixture"
  cp "$v"/packages/files/src/* "$v/panel-fixture/"
  cat panel-fragment.rs >>"$v/panel-fixture/main.rs"
  "${R[@]}" -A dangling-pointers-from-temporaries --test "$v/panel-fixture/main.rs" -o "$v/panel"
  "$v/panel" synthetic_row_hints_and_copy_menu_lexical_paths --nocapture | grep '^ROW ' >"$v/rows.ndjson"
done
for f in paths.tsv rows.ndjson; do cmp "before/$f" "after/$f"; cmp "stack-before/$f" "stack-after/$f"; done
if before/paths-fixture counts after >negative.log 2>&1; then exit 1; fi
grep -E 'single allocation|exact reservation' negative.log
