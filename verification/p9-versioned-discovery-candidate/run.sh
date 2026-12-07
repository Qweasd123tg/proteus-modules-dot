#!/bin/sh
# RUST_DEPS is the debug/deps directory of a coordinated local Core build.
# Set RUSTC explicitly to the matching compiler, or use rustc from PATH.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
: "${RUST_DEPS:?set path to matching Rust rlibs}"
: "${RUSTC:=rustc}"
BASE=$(mktemp -d "${TMPDIR:-/tmp}/discover-versioned.XXXXXXXX")
trap 'rm -rf -- "$BASE"' EXIT
python3 "$HERE/prepare.py" "$1" "$BASE/src"
export CARGO_MANIFEST_DIR="$BASE"
compile() {
"$RUSTC" "$@" --crate-name p9_discover_versioned --edition=2024 "$BASE/src/main.rs" \
    -C strip=symbols -C debuginfo=0 -C codegen-units=1 -C link-arg=-fuse-ld=lld -L "dependency=$RUST_DEPS" \
    --extern anyhow="$RUST_DEPS/libanyhow-48a6154f359090a3.rlib" \
    --extern serde="$RUST_DEPS/libserde-da416b451d7cedae.rlib" \
    --extern serde_json="$RUST_DEPS/libserde_json-0c2db38e8ee8b732.rlib" \
    --extern libc="$RUST_DEPS/liblibc-c1bba6badb4aaec6.rlib" \
    --extern uuid="$RUST_DEPS/libuuid-0c0ae4afc68b9ddb.rlib" \
    --extern proteus_contracts="$RUST_DEPS/libproteus_contracts-1a07753ad7053990.rlib"
}
compile -o "$BASE/check"
mkdir "$BASE/run"
timeout -k 2s 30s "$BASE/check" "$BASE/run"
compile --test -o "$BASE/unit"
timeout -k 2s 20s "$BASE/unit" --exact declarative::manifest::tests::versioned_user_discovery_keeps_runtime_and_inventory_paths_separate
