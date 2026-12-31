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
taskset -c 4 restored/rust-1.100.1/bin/rustc --edition=2024 -O w-viewer-cancel/harness/main.rs "${args[@]}" ${2:-} -o "${1:-w-viewer-cancel/harness/probe}"
