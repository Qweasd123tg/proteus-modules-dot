#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$1" && pwd)
deps=$(CDPATH= cd -- "$2" && pwd)
base=34051698018278e1601defaf248d81fecbdf92c1
d=workflow/coding-workflow/src
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
test "$(git -C "$repo" rev-parse "$base:Cargo.lock")" = f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
git -C "$repo" archive "$base" "$d" | tar -x
cp "$here/final_probe.rs" "$d/tests/"
cp "$here/alloc_probe.rs" "$d/"
printf '\nmod final_probe;\n' >> "$d/tests.rs"
printf '\n#[cfg(test)]\nmod alloc_probe;\n' >> "$d/lib.rs"
compile() {
  name=$1
  rustc --crate-name coding_workflow --test --edition=2024 -D warnings -O "$d/lib.rs" -o "$name" -L "dependency=$deps" \
   --extern "proteus_contracts=$deps/libproteus_contracts-9b9263139a60c843.rlib" \
   --extern "serde_json=$deps/libserde_json-0c2db38e8ee8b732.rlib" \
   --extern "serde=$deps/libserde-1d9c1f905d7760f8.rlib" \
   --extern "rand=$deps/librand-e9373cb74f5d0153.rlib"
  PROTEUS_PROBE_WIRE="$name.wire" "./$name" --test-threads=1 --nocapture > "$name.stats"
}
compile before
git apply --check "$here/../../ready/0457-modules-single-loop-retain-rendered-output.patch"
git apply "$here/../../ready/0457-modules-single-loop-retain-rendered-output.patch"
git apply -R --check "$here/../../ready/0457-modules-single-loop-retain-rendered-output.patch"
rustfmt --check --edition 2024 --config skip_children=true "$d/single_loop.rs" "$d/output_text.rs"
compile after
cmp before.wire after.wire
sha256sum before.wire after.wire
for mode in before after; do echo "$mode:"; grep -E 'firmware|fixture|MiB|failed;|peak' "$mode.stats"; done
