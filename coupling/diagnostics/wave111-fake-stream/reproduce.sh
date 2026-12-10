#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$1" && pwd)
deps=$(CDPATH= cd -- "$2" && pwd)
base=34051698018278e1601defaf248d81fecbdf92c1
d=model/model-pack/src
f=$d/fake.rs
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
mkdir -p "$d"
test "$(git -C "$repo" rev-parse "$base:Cargo.lock")" = f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
git -C "$repo" show "$base:$f" > "$f"
cp "$here/probe.rs" .
cp "$here/local_stream_tests.rs" "$d/"
compile() {
 name=$1
 rustc --test --edition=2024 -D warnings -O probe.rs -o "$name" -L "dependency=$deps" \
   --extern "proteus_contracts=$deps/libproteus_contracts-9b9263139a60c843.rlib" \
   --extern "serde_json=$deps/libserde_json-0c2db38e8ee8b732.rlib" \
   --extern "anyhow=$deps/libanyhow-48a6154f359090a3.rlib" \
   --extern "async_trait=$deps/libasync_trait-dd4af563f8f51a1f.so" \
   --extern "futures_util=$deps/libfutures_util-8bae6aac25946dd4.rlib" \
   --extern "tokio=$deps/libtokio-d5f3462d6c101ff3.rlib" \
   --extern "async_stream=$deps/libasync_stream-f0d2f5f6c10646f3.rlib"
 PROTEUS_PROBE_WIRE="$name.wire" "./$name" --test-threads=1 --nocapture > "$name.stats"
}
go() {
 cp "$f" stock.rs
 printf '\n#[cfg(test)]\nmod local_stream_tests;\n' >> "$f"
 # Rust looks for child modules under the containing directory for an explicit #[path].
 compile "$1"
 mv stock.rs "$f"
}
go baseline
git apply --check "$here/../../ready/0432-modules-fake-stream-split-lazily.patch"
git apply "$here/../../ready/0432-modules-fake-stream-split-lazily.patch"
git apply -R --check "$here/../../ready/0432-modules-fake-stream-split-lazily.patch"
rustfmt --edition 2024 --config skip_children=true --check "$f"
go patch
cmp baseline.wire patch.wire
git apply -R "$here/../../ready/0432-modules-fake-stream-split-lazily.patch"
git apply "$here/prereq-0195.patch"
git apply "$here/prereq-0353.patch"
go prior
git apply --check "$here/stacked-after-0195-0353.patch"
git apply "$here/stacked-after-0195-0353.patch"
git apply -R --check "$here/stacked-after-0195-0353.patch"
go combined
cmp prior.wire combined.wire
sha256sum baseline.wire patch.wire prior.wire combined.wire
for mode in baseline patch prior combined; do echo "$mode:"; cat "$mode.stats"; done
