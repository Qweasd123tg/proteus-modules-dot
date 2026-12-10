#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$1" && pwd)
deps=$(CDPATH= cd -- "$2" && pwd)
base=34051698018278e1601defaf248d81fecbdf92c1
d=model/model-pack/src/adapters
target=$d/anthropic/sanitize.rs
test "$(git -C "$repo" rev-parse "$base:Cargo.lock")" = f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
mkdir -p "$d/anthropic/stream" "$d/anthropic/errors"
for f in "$d/anthropic.rs" "$d/mod.rs" "$d/anthropic/tests.rs" "$d/anthropic/stream.rs" "$d/anthropic/errors.rs" "$d/anthropic/response.rs" "$target" "$d/anthropic/usage.rs" "$d/anthropic/errors/stop_tests.rs" "$d/anthropic/stream/block_tests.rs" "$d/anthropic/stream/start_tests.rs"; do
    git -C "$repo" show "$base:$f" > "$f"
done
sed -n '/^const REDACTED_THINKING_FORMAT:/p' "$d/anthropic.rs" > "$d/anthropic/discriminator.rs"
sed -n '/^fn token_counter(/,/^}/p' "$d/mod.rs" > counter.rs
cp "$d/anthropic/stream/block_tests.rs" "$d/anthropic/block_tests.rs"
cp "$d/anthropic/stream/start_tests.rs" "$d/anthropic/start_tests.rs"
cp "$d/anthropic/errors/stop_tests.rs" "$d/anthropic/stop_tests.rs"
sed -n '/^fn run_trace(/,/^}/p' "$d/anthropic/tests.rs" > stock_dsml.rs
for test in sanitize_provider_text_removes_dsml_tool_call_blocks sanitize_provider_text_removes_loose_dsml_tags stream_trace_filters_split_dsml_tool_blocks stream_trace_filters_incomplete_dsml_closing_marker; do
    printf '#[test]\n' >> stock_dsml.rs
    sed -n "/^fn $test(/,/^}/p" "$d/anthropic/tests.rs" >> stock_dsml.rs
done
cp "$here/probe.rs" "$here/display_probe.rs" .
mkdir -p adapters
ln -s ../model adapters/model
compile() {
    name=$1
    PROBE_WORK="$tmp" rustc --test --edition=2024 -D warnings -O probe.rs -o "$name" -L "dependency=$deps" \
        --extern "proteus_contracts=$deps/libproteus_contracts-9b9263139a60c843.rlib" \
        --extern "serde_json=$deps/libserde_json-0c2db38e8ee8b732.rlib" \
        --extern "reqwest=$deps/libreqwest-446fb6e71747cfdc.rlib" \
        --extern "anyhow=$deps/libanyhow-48a6154f359090a3.rlib"
    DISPLAY_WIRE="$name.wire" "./$name" --test-threads=1 --nocapture > "$name.stats"
}
if [ "${STACK_0376:-0}" = 1 ]; then git apply "$here/prereq-0376.patch"; fi
compile before
git apply --check "$here/../../ready/0478-modules-anthropic-reuse-display-sanitize-buffer.patch"
git apply "$here/../../ready/0478-modules-anthropic-reuse-display-sanitize-buffer.patch"
git apply -R --check "$here/../../ready/0478-modules-anthropic-reuse-display-sanitize-buffer.patch"
rustfmt --check --edition 2024 --config skip_children=true "$target"
compile after
cmp before.wire after.wire
sha256sum *.wire
for name in before after; do echo "$name:"; cat "$name.stats"; done
