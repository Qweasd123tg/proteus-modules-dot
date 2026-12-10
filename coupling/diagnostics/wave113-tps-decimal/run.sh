#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
dep=${DEPS:?set DEPS to the locked Rust 1.95.0 debug dependencies}
mkdir -p bin
flags=(--edition 2024 -Dwarnings -L "dependency=$dep"
       --extern "proteus_extension=$dep/libproteus_extension-324d8f6bf48ced2e.rlib")
for stage in before after stack-before stack-after; do
    src="$stage/packages/tps/src"
    rustc +1.95.0 --test "${flags[@]}" "$src/main.rs" -o "bin/$stage-stock"
    "bin/$stage-stock" --test-threads=1 > "$stage/stock.log"
    rustc +1.95.0 -O "${flags[@]}" "$src/main.rs" -o "bin/$stage-tps"
    mkdir -p "$stage/probe"
    cp "$src/"*.rs fixture.rs "$stage/probe/"
    printf '\n#[cfg(test)] mod fixture;\n' >> "$stage/probe/main.rs"
    rustc +1.95.0 -O --test "${flags[@]}" "$stage/probe/main.rs" -o "bin/$stage-probe"
    "bin/$stage-probe" --test-threads=1 --nocapture fixture:: > "$stage/probe.log"
    grep -o 'WIRE .*' "$stage/probe.log" > "$stage/wire.log"
done
for prefix in '' stack-; do
    cmp "${prefix}before/wire.log" "${prefix}after/wire.log"
    grep -Eo '(DIFF|WORK) .*' "${prefix}"{before,after}/probe.log
    grep -h 'test result:' "${prefix}"{before,after}/{stock,probe}.log
done
sha256sum {before,after,stack-before,stack-after}/wire.log
