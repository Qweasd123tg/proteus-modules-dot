#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sdk=${SDK_DEPS:?set SDK_DEPS to the locked Rust 1.95.0 dependencies}
md=${MARKDOWN_DEPS:?set MARKDOWN_DEPS to the locked Markdown 1.0 native build}
mkdir -p bin
pkg=(rustc +1.95.0 --edition 2024 -C strip=debuginfo -Dwarnings
     -L "dependency=$sdk" -L "dependency=$md"
     --extern "proteus_extension=$sdk/libproteus_extension-324d8f6bf48ced2e.rlib"
     --extern "anyhow=$sdk/libanyhow-d1ff57989e158959.rlib"
     --extern "serde_json=$sdk/libserde_json-665245f5f2b649a8.rlib"
     --extern "markdown=$md/libmarkdown.rlib")
for stage in baseline verify stack-base stack-verify; do
    src="$stage/packages/markdown-render/src"
    "${pkg[@]}" --test "$src/main.rs" -o "bin/$stage-stock"
    "bin/$stage-stock" --test-threads=1 >"$stage/stock.log"
    "${pkg[@]}" -O "$src/main.rs" -o "bin/$stage-render"
    mkdir -p "$stage/probe"
    cp -r "$src/"* "$stage/probe/"
    if [[ "$stage" == *verify ]]; then
        sed -e 's/COLLECT_LANGUAGES/names/' -e 's/PASS_LANGUAGES/languages/' fixture-template.rs > "$stage/probe/fixture.rs"
    else
        sed -e 's/COLLECT_LANGUAGES/names.collect::<Vec<_>>()/' -e 's/PASS_LANGUAGES/\&languages/' fixture-template.rs > "$stage/probe/fixture.rs"
    fi
    printf '\n#[cfg(test)] mod fixture;\n' >> "$stage/probe/main.rs"
    "${pkg[@]}" -O --test "$stage/probe/main.rs" -o "bin/$stage-probe"
    "bin/$stage-probe" --test-threads=1 --nocapture fixture:: > "$stage/probe.log"
    grep -o 'WIRE .*' "$stage/probe.log" > "$stage/wire.log"
    grep -hE 'test result:|DIFF|WORK' "$stage"/{stock,probe}.log
done
cmp baseline/wire.log verify/wire.log
cmp stack-base/wire.log stack-verify/wire.log
sha256sum {baseline,verify,stack-base,stack-verify}/wire.log
