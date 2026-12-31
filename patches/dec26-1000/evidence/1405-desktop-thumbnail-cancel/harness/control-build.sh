#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
r=restored/viewer-owner-w403/target/release/build
args=()
for d in "$r"/*/*/out; do args+=(-L "dependency=$PWD/$d"); done
for cp in anyhow image png gif zune-core zune-jpeg; do
 p=$(find "$r/$cp" -name 'lib*.rlib' | head -1)
 c=${cp/-/_}
 args+=(--extern "$c=$PWD/$p")
done
# libc thread CPU clock via existing rustix debug artifact and all dependencies
dbg=restored/desktop-current-target/debug/build
for d in "$dbg"/*/*/out; do args+=(-L "dependency=$PWD/$d"); done
args+=(--extern "rustix=$PWD/$dbg/rustix/e29bb8877a801a68/out/librustix-e29bb8877a801a68.rlib")
taskset -c 4 restored/rust-1.100.1/bin/rustc --edition=2024 -O w-thumbnail-cancel/harness/webp-control.rs "${args[@]}" -o w-thumbnail-cancel/harness/webp-probe
