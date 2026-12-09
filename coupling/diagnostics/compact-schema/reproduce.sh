#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$1" && pwd)
deps=$(CDPATH= cd -- "$2" && pwd)
base=34051698018278e1601defaf248d81fecbdf92c1
d=model/model-pack/src/adapters
file=$d/openai/request.rs
test "$(git -C "$repo" rev-parse "$base:Cargo.lock")" = f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
mkdir -p "$d/openai"
for f in "$file" "$d/openai/hosted_tools.rs" "$d/openai/model_profile.rs" "$d/openai/compaction.rs" "$d/context_render.rs" "$d/images.rs" "$d/openai.rs"; do
  git -C "$repo" show "$base:$f" > "$f"
done
cp "$file" original.rs
git apply --check "$here/source.patch"
git apply "$here/source.patch"
git apply --reverse --check "$here/source.patch"
rustfmt --check --edition 2024 "$file"
sed -n '/^#\[derive(Debug, Clone, Default)\]$/{N;/struct OpenAiPromptCacheConfig {/!b;:a;/^}/M!{N;ba};p;}' "$d/openai.rs" > prompt_cache.rs
test "$(grep -c '^struct OpenAiPromptCacheConfig' prompt_cache.rs)" = 1
tail -n +2 "$d/openai/compaction.rs" > compaction_body.rs
cp "$here/probe.rs" .
# Exact deps from the native model pack test artifact; includes preserve_order.
rustc --edition=2024 -D warnings -O probe.rs -o probe -L "dependency=$deps" \
  --extern "proteus_contracts=$deps/libproteus_contracts-9b9263139a60c843.rlib" \
  --extern "serde=$deps/libserde-1d9c1f905d7760f8.rlib" \
  --extern "serde_json=$deps/libserde_json-0c2db38e8ee8b732.rlib" \
  --extern "reqwest=$deps/libreqwest-446fb6e71747cfdc.rlib" \
  --extern "base64=$deps/libbase64-88b3339e369f5447.rlib" \
  --extern "anyhow=$deps/libanyhow-48a6154f359090a3.rlib"
./probe
