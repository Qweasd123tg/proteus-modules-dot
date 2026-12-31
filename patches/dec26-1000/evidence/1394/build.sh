#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
r=restored/desktop-current-target/debug/build
args=()
for d in "$r"/*/*/out; do args+=(-L "dependency=$PWD/$d"); done
taskset -c 4 restored/rust-1.100.1/bin/rustc --edition=2024 -O -C strip=debuginfo w-image-witness/main.rs "${args[@]}" --extern serde="$PWD/$r/serde/c3a402f3976184c9/out/libserde-c3a402f3976184c9.rlib" --extern serde_json="$PWD/$r/serde_json/f1c54dbaf2430e21/out/libserde_json-f1c54dbaf2430e21.rlib" --extern gpui_shared_string="$PWD/$r/gpui_shared_string/531eb3223f5cceb6/out/libgpui_shared_string-531eb3223f5cceb6.rlib" --extern rustix="$PWD/$r/rustix/e29bb8877a801a68/out/librustix-e29bb8877a801a68.rlib" --extern proteus_contracts="$PWD/$r/proteus-contracts/8b5ce2b373ad94bb/out/libproteus_contracts-8b5ce2b373ad94bb.rlib" -o w-image-witness/probe
