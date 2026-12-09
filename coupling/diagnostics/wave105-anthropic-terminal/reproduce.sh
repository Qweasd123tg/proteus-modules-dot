#!/bin/sh
# Usage: RUSTUP_TOOLCHAIN=1.95.0 sh reproduce.sh /path/to/Modules /path/to/target/debug/deps
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$1" && pwd)
deps=$(CDPATH= cd -- "$2" && pwd)
base=34051698018278e1601defaf248d81fecbdf92c1
d=model/model-pack/src/adapters
file=$d/anthropic/stream.rs
test "$(git -C "$repo" rev-parse "$base:Cargo.lock")" = f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
mkdir -p "$d/anthropic/stream" "$d/anthropic/errors"
for f in "$d/anthropic.rs" "$d/mod.rs" "$d/anthropic/stream.rs" "$d/anthropic/errors.rs" "$d/anthropic/response.rs" "$d/anthropic/sanitize.rs" "$d/anthropic/usage.rs" "$d/anthropic/errors/stop_tests.rs" "$d/anthropic/stream/block_tests.rs" "$d/anthropic/stream/start_tests.rs"; do
  git -C "$repo" show "$base:$f" > "$f"
done
cp "$file" "$d/anthropic/baseline.rs"
git apply --check "$here/../../ready/0395-modules-anthropic-no-terminal-retain.patch"
git apply "$here/../../ready/0395-modules-anthropic-no-terminal-retain.patch"
git apply --reverse --check "$here/../../ready/0395-modules-anthropic-no-terminal-retain.patch"
rustfmt --check --edition 2024 --config skip_children=true "$file"
sed -n '/^const REDACTED_THINKING_FORMAT:/p' "$d/anthropic.rs" > "$d/anthropic/discriminator.rs"
sed -n '/^fn token_counter(/,/^}/p' "$d/mod.rs" > counter.rs
test "$(wc -l < "$d/anthropic/discriminator.rs")" = 1
test "$(grep -c '^fn token_counter' counter.rs)" = 1

# rustc path modules use their containing dir for non-path child modules.
cp "$d/anthropic/stream/block_tests.rs" "$d/anthropic/block_tests.rs"
cp "$d/anthropic/stream/start_tests.rs" "$d/anthropic/start_tests.rs"
cp "$d/anthropic/errors/stop_tests.rs" "$d/anthropic/stop_tests.rs"
cp "$here/probe.rs" .
mkdir -p adapters
ln -s ../model adapters/model
rustc --edition=2024 --test -D warnings -O probe.rs -o probe -L "dependency=$deps" \
  --extern "proteus_contracts=$deps/libproteus_contracts-9b9263139a60c843.rlib" \
  --extern "serde_json=$deps/libserde_json-0c2db38e8ee8b732.rlib" \
  --extern "reqwest=$deps/libreqwest-446fb6e71747cfdc.rlib" \
  --extern "anyhow=$deps/libanyhow-48a6154f359090a3.rlib"
./probe --test-threads=1 --nocapture
