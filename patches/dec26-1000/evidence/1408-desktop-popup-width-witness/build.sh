#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
r=restored/desktop-current-target/debug/build
shopt -s nullglob
args=()
for d in "$r"/*/*/out; do args+=(-L "dependency=$PWD/$d"); native=("$d"/*.a); (("${#native[@]}"==0)) || args+=(-L "native=$PWD/$d"); done
sysroot="$PWD/restored/tui-sysroot/usr/lib/x86_64-linux-gnu"
taskset -c 4 restored/rust-1.100.1/bin/rustc --edition=2024 -O -C strip=debuginfo "${1:-w-popup-resize/main.rs}" ${3:-} "${args[@]}" -L native="$sysroot" --extern gpui_platform_linux="$PWD/$r/gpui-fast-linux/12dbb83ade358e38/out/libgpui_platform_linux-12dbb83ade358e38.rlib" --extern gpui_base="$PWD/$r/gpui-base/160aa8ce4cb7a6c9/out/libgpui_base-160aa8ce4cb7a6c9.rlib" --extern gpui="$PWD/$r/gpui-fast/56b6cc4d1d93eb12/out/libgpui-56b6cc4d1d93eb12.rlib" --extern serde_json="$PWD/$r/serde_json/f1c54dbaf2430e21/out/libserde_json-f1c54dbaf2430e21.rlib" --extern rustix="$PWD/$r/rustix/e29bb8877a801a68/out/librustix-e29bb8877a801a68.rlib" --extern gpui_kit="$PWD/$r/gpui-kit/1e2eed9afc5555cb/out/libgpui_kit-1e2eed9afc5555cb.rlib" --extern memchr="$PWD/$r/memchr/7befb14e34a55737/out/libmemchr-7befb14e34a55737.rlib" -o "${2:-w-popup-resize/probe}"
