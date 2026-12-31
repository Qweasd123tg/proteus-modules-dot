#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
r=restored/desktop-current-target/debug/build
shopt -s nullglob
args=()
for d in "$r"/*/*/out; do args+=(-L "dependency=$PWD/$d"); native=("$d"/*.a); (("${#native[@]}"==0)) || args+=(-L "native=$PWD/$d"); done
sysroot="$PWD/restored/tui-sysroot/usr/lib/x86_64-linux-gnu"
taskset -c 4 restored/rust-1.100.1/bin/rustc --edition=2024 -O -C strip=debuginfo "${1:-w-readiness/main.rs}" ${3:-} "${args[@]}" -L native="$sysroot" --extern gpui_platform_linux="$PWD/$r/gpui-fast-linux/12dbb83ade358e38/out/libgpui_platform_linux-12dbb83ade358e38.rlib" --extern gpui_base="$PWD/$r/gpui-base/160aa8ce4cb7a6c9/out/libgpui_base-160aa8ce4cb7a6c9.rlib" --extern gpui="$PWD/$r/gpui-fast/56b6cc4d1d93eb12/out/libgpui-56b6cc4d1d93eb12.rlib" --extern gpui_kit="$PWD/$r/gpui-kit/1e2eed9afc5555cb/out/libgpui_kit-1e2eed9afc5555cb.rlib" --extern anyhow="$PWD/$r/anyhow/fc0c51c851110fda/out/libanyhow-fc0c51c851110fda.rlib" --extern async_channel="$PWD/$r/async-channel/e8cbf7c3ce729260/out/libasync_channel-e8cbf7c3ce729260.rlib" -o "${2:-w-viewer-pending/probe}"
