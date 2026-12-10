#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$1" && pwd)
deps=$(CDPATH= cd -- "$2" && pwd)
base=34051698018278e1601defaf248d81fecbdf92c1
d=model/model-pack/src/adapters/openai
f=$d/errors.rs
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
mkdir -p "$d" adapters
test "$(git -C "$repo" rev-parse "$base:Cargo.lock")" = f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
git -C "$repo" show "$base:$f" > "$f"
cp "$here/probe.rs" .
cp "$here/normalizer_probe.rs" "$d/"
python3 - "$f" "$d/old_body.rs" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text()
begin=s.index('    let parsed = serde_json::from_slice::<Value>(&body).ok();')
end=s.index('\n}\n\npub(super) fn failure_from_error_value',begin)
body=s[begin:end].replace('    Err(anyhow::Error::new(failure))','    failure')
assert body.endswith('    failure')
Path(sys.argv[2]).write_text('fn fixture_http_projection(status: reqwest::StatusCode, body: Vec<u8>) -> ModelFailure {\n'+body+'\n}\n')
PY
compile() {
 name=$1; shift
 rustc --test --edition=2024 -D warnings -O "$@" probe.rs -o "$name" -L "dependency=$deps" \
   --extern "proteus_contracts=$deps/libproteus_contracts-9b9263139a60c843.rlib" \
   --extern "serde_json=$deps/libserde_json-0c2db38e8ee8b732.rlib" \
   --extern "serde=$deps/libserde-1d9c1f905d7760f8.rlib" \
   --extern "anyhow=$deps/libanyhow-48a6154f359090a3.rlib" \
   --extern "reqwest=$deps/libreqwest-446fb6e71747cfdc.rlib" \
   --extern "regex_lite=$deps/libregex_lite-d4eb2fc0e5d6ade9.rlib"
 PROTEUS_PROBE_WIRE="$name.wire" "./$name" --test-threads=1 --nocapture > "$name.stats"
}
cp "$f" "$d/stock.rs"
printf '\n#[cfg(test)]\ninclude!("normalizer_probe.rs");\n' >> "$f"
compile before
mv "$d/stock.rs" "$f"
git apply --check "$here/../../ready/0426-modules-lazy-openai-error-fallback.patch"
git apply "$here/../../ready/0426-modules-lazy-openai-error-fallback.patch"
git apply -R --check "$here/../../ready/0426-modules-lazy-openai-error-fallback.patch"
rustfmt --check --edition 2024 --config skip_children=true "$f"
printf '\n#[cfg(test)]\ninclude!("normalizer_probe.rs");\n' >> "$f"
compile after --cfg lazy_wire
cmp before.wire after.wire
sha256sum before.wire after.wire
for mode in before after; do echo "$mode:"; cat "$mode.stats"; done
