#!/bin/sh
# Documentary portable recipe; do not run without an explicit isolated compiler grant.
# Supply absolute paths to the exact pinned toolchain and Desktop artifact build root.
set -eu
variant=${1:?v1 or v2}
mode=${2:?system or counting}
case "$variant" in v1|v2) : ;; *) exit 1 ;; esac
: "${PRUNE_RUSTC:?path to the verified rustc 1.100.1}"
: "${PRUNE_TARGET_BUILD_ROOT:?path to the verified Desktop debug/build artifact root}"
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$base/$variant"
r=$PRUNE_TARGET_BUILD_ROOT
set -- "$PRUNE_RUSTC" --edition=2024 -O -C codegen-units=1 \
  --extern gpui_shared_string="$r/gpui_shared_string/531eb3223f5cceb6/out/libgpui_shared_string-531eb3223f5cceb6.rlib" \
  --extern slotmap="$r/slotmap/1e4ee6b7804a3a8e/out/libslotmap-1e4ee6b7804a3a8e.rlib" \
  -L "dependency=$r/smol_str/5fc6e4ee016e114d/out" \
  -L "dependency=$r/gpui_shared_string/531eb3223f5cceb6/out" \
  -L "dependency=$r/slotmap/1e4ee6b7804a3a8e/out" \
  fixture.rs -o "fixture-$mode"
case "$mode" in counting) set -- "$@" --cfg count_prunes ;; system) : ;; *) exit 1 ;; esac
for libdir in "$r"/*/*/out; do set -- "$@" -L "dependency=$libdir"; done
exec "$@"
