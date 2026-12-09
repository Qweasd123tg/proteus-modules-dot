#!/bin/sh
# Usage: RUSTUP_TOOLCHAIN=1.95.0 sh ./reproduce.sh /path/to/Modules /path/to/target/debug/deps
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$1" && pwd)
deps=$(CDPATH= cd -- "$2" && pwd)
base=34051698018278e1601defaf248d81fecbdf92c1
file=model/model-pack/src/adapters/openai/go/catalog.rs
seed=model/model-pack/src/adapters/openai/go/catalog-seed.json
test "$(git -C "$repo" rev-parse "$base:Cargo.lock")" = f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$tmp/work/$(dirname "$file")"
git -C "$repo" show "$base:$file" > "$tmp/baseline.rs"
git -C "$repo" show "$base:$seed" > "$tmp/seed.json"
cp "$tmp/baseline.rs" "$tmp/work/$file"
cp "$here/probe.rs" "$tmp/probe.rs"
(cd "$tmp/work"
 git apply --check "$here/source.patch"
 git apply "$here/source.patch"
 git apply --reverse --check "$here/source.patch"
 rustfmt --check --edition 2024 "$file")
(cd "$tmp"
 rustc --edition=2024 --test -D warnings -O probe.rs -o probe -L "dependency=$deps" \
    --extern "anyhow=$deps/libanyhow-48a6154f359090a3.rlib" \
    --extern "serde=$deps/libserde-6455e549495d5c5a.rlib" \
    --extern "serde_json=$deps/libserde_json-fc5319c44e5b84a2.rlib" \
    --extern "proteus_contracts=$deps/libproteus_contracts-9c2f336430d33206.rlib"
 ./probe --test-threads=1 --nocapture)
