#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
deps=${DEPS:?set DEPS to the locked Rust 1.95.0 dependencies}
r=(rustc +1.95.0 --edition 2024 -C strip=debuginfo -Dwarnings -L "dependency=$deps"
    --extern "proteus_extension=$deps/libproteus_extension-324d8f6bf48ced2e.rlib"
    --extern "serde_json=$deps/libserde_json-665245f5f2b649a8.rlib")
mkdir -p bin
for s in before after stack-before stack-after; do
    src="$s/packages/quota/src/main.rs"
    "${r[@]}" --test "$src" -o "bin/$s-test"
    "bin/$s-test" --test-threads=1 > "$s/test.log"
    grep 'test result:' "$s/test.log"
    "${r[@]}" -O "$src" -o "bin/$s-quota"
done
