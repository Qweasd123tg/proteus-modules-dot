#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$1" && pwd)
deps=$(CDPATH= cd -- "$2" && pwd)
base=34051698018278e1601defaf248d81fecbdf92c1
d=model/model-pack/src/adapters/openai/go
file=$d/quota.rs
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
mkdir -p "$d"
test "$(git -C "$repo" rev-parse "$base:Cargo.lock")" = f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
git -C "$repo" show "$base:$file" > "$file"
cp "$here/probe.rs" .
compile() {
 name=$1
 rustc --edition=2024 -D warnings -O probe.rs -o "$name" -L "dependency=$deps" \
   --extern "proteus_contracts=$deps/libproteus_contracts-9b9263139a60c843.rlib" \
   --extern "serde_json=$deps/libserde_json-0c2db38e8ee8b732.rlib" \
   --extern "serde=$deps/libserde-1d9c1f905d7760f8.rlib" \
   --extern "chrono=$deps/libchrono-f883de2dc8482780.rlib" \
   --extern "anyhow=$deps/libanyhow-48a6154f359090a3.rlib"
 "./$name" "$name.wire" > "$name.stats"
}
compile before
git apply --check "$here/../../ready/0450-modules-go-project-budget-rows-while-parsing.patch"
git apply "$here/../../ready/0450-modules-go-project-budget-rows-while-parsing.patch"
git apply -R --check "$here/../../ready/0450-modules-go-project-budget-rows-while-parsing.patch"
rustfmt --edition 2024 --config skip_children=true --check "$file"
compile after
cmp before.wire after.wire
sha256sum before.wire after.wire
for mode in before after; do echo "$mode:"; cat "$mode.stats"; done
