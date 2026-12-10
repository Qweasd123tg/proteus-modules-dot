#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$1" && pwd)
deps=$(CDPATH= cd -- "$2" && pwd)
base=34051698018278e1601defaf248d81fecbdf92c1
d=model/model-pack/src/adapters/openai/go
f=$d/catalog.rs
test "$(git -C "$repo" rev-parse "$base:Cargo.lock")" = f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
mkdir -p "$d" adapters
git -C "$repo" show "$base:$f" > "$f"
git -C "$repo" show "$base:$d/catalog-seed.json" > seed.json
cp "$here/probe.rs" .
cp "$here/harness/catalog_probe.rs" "$d/"
build() {
 rustc --test --edition=2024 -D warnings -O probe.rs -o "$1" -L "dependency=$deps" \
   --extern "proteus_contracts=$deps/libproteus_contracts-9b9263139a60c843.rlib" \
   --extern "serde=$deps/libserde-1d9c1f905d7760f8.rlib" \
   --extern "serde_json=$deps/libserde_json-0c2db38e8ee8b732.rlib" \
   --extern "anyhow=$deps/libanyhow-48a6154f359090a3.rlib"
 PROTEUS_PROBE_WIRE="$1.wire" ./"$1" --nocapture --test-threads=1 > "$1.stats"
}
build original
git apply --check "$here/../../ready/0415-modules-open-code-go-own-validated-catalog.patch"
git apply "$here/../../ready/0415-modules-open-code-go-own-validated-catalog.patch"
git apply -R --check "$here/../../ready/0415-modules-open-code-go-own-validated-catalog.patch"
rustfmt --edition 2024 --check "$f"
build patched
cmp original.wire patched.wire
git apply -R "$here/../../ready/0415-modules-open-code-go-own-validated-catalog.patch"
git apply --include='*/go/catalog.rs' "$here/../../ready/0177-modules-share-usable-catalog-label.patch"
git apply --include='*/go/catalog.rs' "$here/../../ready/0382-modules-go-scan-catalog-modalities-in-place.patch"
build prior
git apply --check "$here/stacked-after-0177-0382.patch"
git apply "$here/stacked-after-0177-0382.patch"
git apply -R --check "$here/stacked-after-0177-0382.patch"
build combined
cmp prior.wire combined.wire
sha256sum original.wire patched.wire prior.wire combined.wire 
for mode in original patched prior combined; do echo "$mode:"; cat "$mode.stats"; done
