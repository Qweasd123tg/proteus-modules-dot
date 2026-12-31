#!/bin/sh
# Only run under explicit parent compiler grant.
set -eu
cd "$(CDPATH="" cd -- "$(dirname -- "$0")" && pwd)"
mode=${1:-system}
target=${TARGET_BUILD:?set TARGET_BUILD to the existing pinned debug/build directory}
rustc=${RUSTC:?set RUSTC to the pinned Rust 1.100.1 compiler}
set -- "$rustc" --edition=2024 -O -C codegen-units=1 \
  --extern gpui_shared_string="$target/gpui_shared_string/531eb3223f5cceb6/out/libgpui_shared_string-531eb3223f5cceb6.rlib" \
  --extern serde="$target/serde/c3a402f3976184c9/out/libserde-c3a402f3976184c9.rlib" \
  fixture.rs -o "fixture-$mode"
case "$mode" in
    counting) set -- "$@" --cfg count_alloc ;;
    system) : ;;
    *) exit 1;;
esac
for libdir in "$target"/*/*/out; do
  set -- "$@" -L "dependency=$libdir"
done
exec "$@"
