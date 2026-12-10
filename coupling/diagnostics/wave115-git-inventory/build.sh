#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
des=${DEPS:?set DEPS to the locked Rust 1.95.0 dependencies}
mkdir -p bin
rs=(rustc +1.95.0 --edition 2024 -C strip=debuginfo -Dwarnings -L "dependency=$des"
    --extern "proteus_extension=$des/libproteus_extension-324d8f6bf48ced2e.rlib"
    --extern "serde_json=$des/libserde_json-665245f5f2b649a8.rlib")
for v in before after stack-before stack-after; do
  src="$v/packages/git/src/main.rs"
  "${rs[@]}" --test "$src" -o "bin/$v-stock"
  "bin/$v-stock" --test-threads=1 >"$v/stock.log"
  grep 'test result:' "$v/stock.log"
  "${rs[@]}" -O "$src" -o "bin/$v-git-display"
done
