#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$1" && pwd)
deps=$(CDPATH= cd -- "$2" && pwd)
base=34051698018278e1601defaf248d81fecbdf92c1
src=model/model-pack/src/adapters/openai
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
test "$(git -C "$repo" rev-parse "$base:Cargo.lock")" = f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
mkdir -p "$src"
for f in model_profile.rs hosted_tools.rs; do
    git -C "$repo" show "$base:$src/$f" > "$src/$f"
done
git -C "$repo" show "$base:$src/compaction.rs" | sed '1d' > compaction_body.rs
cp "$here/probe.rs" "$here/profile_probe.rs" .
# Baseline has one untouched long verbosity diagnostic which also needs rustfmt.
cp "$src/model_profile.rs" beforefmt.rs
rustfmt --edition 2024 --config skip_children=true beforefmt.rs
diff -U0 "$src/model_profile.rs" beforefmt.rs > baseline-format.diff || test "$?" = 1
compile() {
    name=$1; flavor=$2
    if [ "$flavor" = ordered ]; then
        contracts=9b9263139a60c843; serde=1d9c1f905d7760f8; json=0c2db38e8ee8b732; req=446fb6e71747cfdc
    else
        contracts=9c2f336430d33206; serde=6455e549495d5c5a; json=fc5319c44e5b84a2; req=f89a11a2bd99d970
    fi
    rustc --test --edition=2024 -D warnings -O probe.rs -o "$name" -L "dependency=$deps" \
        --extern "proteus_contracts=$deps/libproteus_contracts-$contracts.rlib" \
        --extern "serde_json=$deps/libserde_json-$json.rlib" \
        --extern "serde=$deps/libserde-$serde.rlib" \
        --extern "anyhow=$deps/libanyhow-48a6154f359090a3.rlib" \
        --extern "reqwest=$deps/libreqwest-$req.rlib"
    PROFILE_WIRE="$name.wire" "./$name" --test-threads=1 --nocapture > "$name.stats"
}
compile before_ordered ordered
compile before_sorted sorted
git apply --check "$here/../../ready/0466-modules-lazy-compaction-profile-default.patch"
git apply "$here/../../ready/0466-modules-lazy-compaction-profile-default.patch"
git apply -R --check "$here/../../ready/0466-modules-lazy-compaction-profile-default.patch"
cp "$src/model_profile.rs" afterfmt.rs
rustfmt --edition 2024 --config skip_children=true afterfmt.rs
diff -U0 "$src/model_profile.rs" afterfmt.rs > patched-format.diff || test "$?" = 1
grep -e "^[-+][^+-]" baseline-format.diff > old-format-changes
grep -e "^[-+][^+-]" patched-format.diff > new-format-changes
cmp old-format-changes new-format-changes
compile after_ordered ordered
compile after_sorted sorted
cmp before_ordered.wire after_ordered.wire
cmp before_sorted.wire after_sorted.wire
sha256sum *.wire
for mode in before_ordered after_ordered before_sorted after_sorted; do echo "$mode:"; cat "$mode.stats"; done
