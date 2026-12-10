#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$1" && pwd)
deps=$(CDPATH= cd -- "$2" && pwd)
base=34051698018278e1601defaf248d81fecbdf92c1
d=model/model-pack/src/adapters
file=$d/anthropic.rs
test "$(git -C "$repo" rev-parse "$base:Cargo.lock")" = f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
mkdir -p "$d/anthropic"
for f in "$file" "$d/anthropic/errors.rs" "$d/anthropic/response.rs" "$d/anthropic/sanitize.rs" "$d/anthropic/usage.rs" "$d/mod.rs"; do
  git -C "$repo" show "$base:$f" > "$f"
done
sed -n '/^const REDACTED_THINKING_FORMAT:/p' "$file" > "$d/anthropic/discriminator.rs"
sed -n '/^fn token_counter(/,/^}/p' "$d/mod.rs" > token_counter.rs
cp "$here/probe.rs" .
cp "$here/harness/adapter_probe.rs" "$d/anthropic/"
mkdir -p adapters
build() {
  python3 - "$file" "$d/anthropic/decode_body.rs" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text()
a='        let response_text = response.text().await?;\n'
b='\n    }\n\n    async fn stream_response'
start=s.index(a)+len(a)
end=s.index(b,start)
body=s[start:end]
assert body.strip().startswith('if !status.is_success()')
assert body.strip().endswith('Ok(response)')
Path(sys.argv[2]).write_text('fn decode_body(status: reqwest::StatusCode, response_text: String) -> anyhow::Result<crate::model_standard::CanonicalModelResponse> {\n'+body+'\n}\n')
PY
  rustc --edition=2024 -D warnings -O probe.rs -o "$1" -L "dependency=$deps" \
    --extern "proteus_contracts=$deps/libproteus_contracts-9b9263139a60c843.rlib" \
    --extern "serde_json=$deps/libserde_json-0c2db38e8ee8b732.rlib" \
    --extern "reqwest=$deps/libreqwest-446fb6e71747cfdc.rlib" \
    --extern "anyhow=$deps/libanyhow-48a6154f359090a3.rlib"
  ./"$1" "$1.wire" > "$1.stats"
}
build before
git apply --check "$here/../../ready/0410-modules-anthropic-drop-http-wire-body.patch"
git apply "$here/../../ready/0410-modules-anthropic-drop-http-wire-body.patch"
git apply --reverse --check "$here/../../ready/0410-modules-anthropic-drop-http-wire-body.patch"
rustfmt --check --edition 2024 --config skip_children=true "$file"
build after
cmp before.wire after.wire
echo "Byte-identical response body results (sha256): $(sha256sum after.wire | cut -d' ' -f1)"
cat before.stats after.stats
before=$(awk '/peak-live/{print $6}' before.stats)
after=$(awk '/peak-live/{print $6}' after.stats)
test "$((before-after))" -gt 1000000
