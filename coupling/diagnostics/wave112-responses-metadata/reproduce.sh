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
sed -n '/^#\[derive(Debug, Clone, Default)\]$/{N;/struct OpenAiPromptCacheConfig {/!b;:a;/^}/M!{N;ba};p;}' "$d/openai.rs" > prompt_cache.rs
tail -n +2 "$d/openai/compaction.rs" > compaction_body.rs
cp "$here/probe.rs" "$here/metadata_probe.rs" .
build() {
  ur=$1
  name=$2
  if [ "$ur" = ordered ]; then
    contracts=9b9263139a60c843; serde=1d9c1f905d7760f8; json=0c2db38e8ee8b732; req=446fb6e71747cfdc
  else
    contracts=9c2f336430d33206; serde=6455e549495d5c5a; json=fc5319c44e5b84a2; req=f89a11a2bd99d970
  fi
  rustc --edition=2024 -D warnings -O probe.rs -o "$name" -L "dependency=$deps" \
    --extern "proteus_contracts=$deps/libproteus_contracts-$contracts.rlib" \
    --extern "serde=$deps/libserde-$serde.rlib" \
    --extern "serde_json=$deps/libserde_json-$json.rlib" \
    --extern "reqwest=$deps/libreqwest-$req.rlib" \
    --extern "base64=$deps/libbase64-88b3339e369f5447.rlib" \
    --extern "anyhow=$deps/libanyhow-48a6154f359090a3.rlib"
  ./"$name" "$name.wire" > "$name.stats"
}
build ordered orig
build sorted orig_sorted
git apply --check "$here/../../ready/0439-modules-responses-build-final-metadata-map.patch"
git apply "$here/../../ready/0439-modules-responses-build-final-metadata-map.patch"
git apply --reverse --check "$here/../../ready/0439-modules-responses-build-final-metadata-map.patch"
rustfmt --check --edition 2024 "$file"
build ordered patch
build sorted patch_sorted
cmp orig.wire patch.wire
cmp orig_sorted.wire patch_sorted.wire
git apply -R "$here/../../ready/0439-modules-responses-build-final-metadata-map.patch"
git apply --include="$file" "$here/prereq-0347.patch"
git apply --include="$file" "$here/prereq-0392.patch"
build ordered prior
git apply --check "$here/stacked-after-0347-0392.patch"
git apply "$here/stacked-after-0347-0392.patch"
git apply -R --check "$here/stacked-after-0347-0392.patch"
build ordered combined
cmp prior.wire combined.wire
sha256sum *.wire
for name in orig patch orig_sorted patch_sorted prior combined; do echo "$name:"; cat "$name.stats"; done
