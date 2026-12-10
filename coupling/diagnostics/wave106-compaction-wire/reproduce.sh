#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$1" && pwd)
deps=$(CDPATH= cd -- "$2" && pwd)
base=34051698018278e1601defaf248d81fecbdf92c1
d=hook/codex-context-preparation/src
file=$d/summary.rs
test "$(git -C "$repo" rev-parse "$base:Cargo.lock")" = f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
mkdir -p "$d/upstream"
for f in "$file" "$d/host_call.rs" "$d/message_text.rs" "$d/upstream/compact_prompt.md" "$d/upstream/summary_prefix.md"; do
  git -C "$repo" show "$base:$f" > "$f"
done
cp "$here/probe.rs" .
build() {
  rustc --edition=2024 -D warnings -O probe.rs -o "$1" -L "dependency=$deps" \
    --extern "proteus_contracts=$deps/libproteus_contracts-9b9263139a60c843.rlib" \
    --extern "serde_json=$deps/libserde_json-0c2db38e8ee8b732.rlib" \
    --extern "rand=$deps/librand-3430a9a5d9a19162.rlib"
  ./"$1" "$1.wire" > "$1.stats"
}
build before
git apply --check "$here/../../ready/0401-modules-codex-summary-drop-wire-before-render.patch"
git apply "$here/../../ready/0401-modules-codex-summary-drop-wire-before-render.patch"
git apply --reverse --check "$here/../../ready/0401-modules-codex-summary-drop-wire-before-render.patch"
rustfmt --check --edition 2024 --config skip_children=true "$file"
build after
cmp before.wire after.wire
echo "Byte-identical fixture outputs/diagnostics (sha256): $(sha256sum after.wire | cut -d' ' -f1)"
cat before.stats after.stats
before=$(awk '/peak-live/{print $6}' before.stats)
after=$(awk '/peak-live/{print $6}' after.stats)
test "$((before-after))" -gt 1000000
