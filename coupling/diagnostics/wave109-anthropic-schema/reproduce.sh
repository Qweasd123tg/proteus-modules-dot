#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$1" && pwd)
deps=$(CDPATH= cd -- "$2" && pwd)
base=34051698018278e1601defaf248d81fecbdf92c1
d=model/model-pack/src/adapters
f=$d/anthropic/request.rs
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
mkdir -p "$d/anthropic"
test "$(git -C "$repo" rev-parse "$base:Cargo.lock")" = f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
for f0 in "$d/anthropic.rs" "$f" "$d/anthropic/tests.rs" "$d/anthropic/request_tests.rs" "$d/context_render.rs" "$d/images.rs"; do
 git -C "$repo" show "$base:$f0" > "$f0"
done
sed -n '/^#\[derive(Debug, Clone, Default)\]/,/^#\[derive(Debug, Clone, Copy)\]/{/^#\[derive(Debug, Clone, Copy)\]/!p;}' "$d/anthropic.rs" > cache_config.rs
sed -n '/^const REDACTED_THINKING_FORMAT:/p' "$d/anthropic.rs" > discriminator.rs
cp "$here/probe.rs" .
cp "$here/request_probe.rs" .
compile() {
 name=$1
 shift
 rustc --edition=2024 -D warnings -O "$@" probe.rs -o "$name" -L "dependency=$deps" \
   --extern "proteus_contracts=$deps/libproteus_contracts-9b9263139a60c843.rlib" \
   --extern "serde_json=$deps/libserde_json-0c2db38e8ee8b732.rlib" \
   --extern "base64=$deps/libbase64-88b3339e369f5447.rlib" \
   --extern "anyhow=$deps/libanyhow-48a6154f359090a3.rlib"
 "./$name" "$name.wire" > "$name.stats"
}
compile baseline
git apply --check "$here/../../ready/0421-modules-anthropic-move-tool-schema.patch"
git apply "$here/../../ready/0421-modules-anthropic-move-tool-schema.patch"
git apply -R --check "$here/../../ready/0421-modules-anthropic-move-tool-schema.patch"
rustfmt --edition 2024 --config skip_children=true --check "$d/anthropic.rs" "$f" "$d/anthropic/tests.rs" "$d/anthropic/request_tests.rs"
compile patch --cfg owned_wire
cmp baseline.wire patch.wire
git apply -R "$here/../../ready/0421-modules-anthropic-move-tool-schema.patch"
git apply "$here/prereq-0352.patch"
git apply "$here/prereq-0410.patch"
compile prior
git apply --check "$here/stacked-after-0352.patch"
git apply "$here/stacked-after-0352.patch"
git apply -R --check "$here/stacked-after-0352.patch"
compile combined --cfg owned_wire
cmp prior.wire combined.wire
sha256sum baseline.wire patch.wire prior.wire combined.wire
for mode in baseline patch prior combined; do echo "$mode:"; cat "$mode.stats"; done
