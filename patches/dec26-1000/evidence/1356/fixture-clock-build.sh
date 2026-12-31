#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
r=restored/desktop-current-target/debug/build
shopt -s nullglob
args=()
for d in "$r"/*/*/out; do args+=(-L "dependency=$PWD/$d"); native=("$d"/*.a); (("${#native[@]}"==0)) || args+=(-L "native=$PWD/$d"); done
sysroot="$PWD/restored/tui-sysroot/usr/lib/x86_64-linux-gnu"
taskset -c 4 restored/rust-1.100.1/bin/rustc --edition=2024 --test -O -C strip=debuginfo w-svg-owner/fixture/main.rs "${args[@]}" -L native="$sysroot" --extern gpui="$PWD/$r/gpui-fast/56b6cc4d1d93eb12/out/libgpui-56b6cc4d1d93eb12.rlib" --extern anyhow="$PWD/$r/anyhow/fc0c51c851110fda/out/libanyhow-fc0c51c851110fda.rlib" --extern roxmltree="$PWD/$r/roxmltree/14f10a63915a0372/out/libroxmltree-14f10a63915a0372.rlib" --extern rustix="$PWD/$r/rustix/e29bb8877a801a68/out/librustix-e29bb8877a801a68.rlib" -o w-svg-owner/fixture-clock-test
