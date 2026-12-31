#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
r=restored/desktop-current-target/debug/build
args=()
for d in "$r"/*/*/out; do args+=(-L "dependency=$PWD/$d"); done
taskset -c 4 restored/rust-1.100.1/bin/rustc --edition=2024 -O -C strip=debuginfo w-lane-width-witness/parity.rs "${args[@]}" --extern anyhow="$PWD/$r/anyhow/fc0c51c851110fda/out/libanyhow-fc0c51c851110fda.rlib" --extern serde="$PWD/$r/serde/c3a402f3976184c9/out/libserde-c3a402f3976184c9.rlib" --extern serde_json="$PWD/$r/serde_json/f1c54dbaf2430e21/out/libserde_json-f1c54dbaf2430e21.rlib" --extern gpui_shared_string="$PWD/$r/gpui_shared_string/531eb3223f5cceb6/out/libgpui_shared_string-531eb3223f5cceb6.rlib" --extern rustix="$PWD/$r/rustix/e29bb8877a801a68/out/librustix-e29bb8877a801a68.rlib" -o w-lane-width-witness/parity
