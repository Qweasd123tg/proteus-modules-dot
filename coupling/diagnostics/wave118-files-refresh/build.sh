#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
dep=${DEPS:?set DEPS to the locked Rust 1.95.0 dependencies}
r=(rustc +1.95.0 --edition 2024 -C strip=debuginfo -Dwarnings -L "dependency=$dep"
    --extern "proteus_extension=$dep/libproteus_extension-324d8f6bf48ced2e.rlib"
    --extern "serde_json=$dep/libserde_json-665245f5f2b649a8.rlib")
mkdir -p bin
for s in before after stack-before stack-after; do
    src="$s/packages/files/src/main.rs"
    # Existing test-only pointer comparison lint in tree_tests.rs.
    "${r[@]}" --test -A dangling-pointers-from-temporaries "$src" -o "bin/$s-test"
    "bin/$s-test" --test-threads=1 > "$s/test.log"
    grep 'test result:' "$s/test.log"
    "${r[@]}" -O "$src" -o "bin/$s-files"
done
