#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$1" && pwd)
deps=$(CDPATH= cd -- "$2" && pwd)
base=34051698018278e1601defaf248d81fecbdf92c1
d=model/model-pack/src/adapters
target=$d/context_render.rs
test "$(git -C "$repo" rev-parse "$base:Cargo.lock")" = f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
mkdir -p "$d/openai" "$d/anthropic"
for f in "$target" "$d/images.rs" "$d/openai.rs" "$d/openai/request.rs" "$d/openai/request_tests.rs" "$d/openai/hosted_tools.rs" "$d/openai/model_profile.rs" "$d/openai/compaction.rs" "$d/anthropic.rs" "$d/anthropic/request.rs" "$d/anthropic/request_tests.rs"; do
    git -C "$repo" show "$base:$f" > "$f"
done
sed -n '/^#\[derive(Debug, Clone, Default)\]$/{N;/struct OpenAiPromptCacheConfig {/!b;:a;/^}/M!{N;ba};p;}' "$d/openai.rs" > openai_cache.rs
sed -n '/^#\[derive(Debug, Clone, Default)\]/,/^#\[derive(Debug, Clone, Copy)\]/{/^#\[derive(Debug, Clone, Copy)\]/!p;}' "$d/anthropic.rs" > anthropic_cache.rs
sed -n '/^const REDACTED_THINKING_FORMAT:/p' "$d/anthropic.rs" > anthropic_discriminator.rs
tail -n +2 "$d/openai/compaction.rs" > compaction_body.rs
extract_test() {
    printf '#[test]\n'
    sed -n "/^fn $2(/,/^}/p" "$1"
}
extract_test "$d/anthropic/request_tests.rs" canonical_prefix_preserves_legacy_system_and_cache_semantics > stock_anthropic.rs
extract_test "$d/anthropic/request_tests.rs" canonical_prefix_keeps_separators_for_empty_legacy_parts >> stock_anthropic.rs
extract_test "$d/openai/request_tests.rs" request_preserves_instruction_order_and_file_content_without_mutating_source > stock_openai.rs
cp "$here/probe.rs" "$here/prefix_probe.rs" .
compile() {
    phase=$1
    rustc --test --edition=2024 -D warnings -O probe.rs -o "$phase" -L "dependency=$deps" \
        --extern "proteus_contracts=$deps/libproteus_contracts-9b9263139a60c843.rlib" \
        --extern "serde=$deps/libserde-1d9c1f905d7760f8.rlib" \
        --extern "serde_json=$deps/libserde_json-0c2db38e8ee8b732.rlib" \
        --extern "reqwest=$deps/libreqwest-446fb6e71747cfdc.rlib" \
        --extern "base64=$deps/libbase64-88b3339e369f5447.rlib" \
        --extern "anyhow=$deps/libanyhow-48a6154f359090a3.rlib"
    INSTRUCTION_WIRE="$phase.wire" "./$phase" --test-threads=1 --nocapture > "$phase.stats"
}
compile before
git apply --check "$here/../../ready/0472-modules-render-small-instruction-prefix-without-list.patch"
git apply "$here/../../ready/0472-modules-render-small-instruction-prefix-without-list.patch"
git apply -R --check "$here/../../ready/0472-modules-render-small-instruction-prefix-without-list.patch"
rustfmt --check --edition 2024 "$target"
compile after
cmp before.wire after.wire
sha256sum before.wire after.wire
for phase in before after; do echo "$phase:"; cat "$phase.stats"; done
