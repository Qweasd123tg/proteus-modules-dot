#!/usr/bin/env bash
set -euo pipefail
export CARGO_PKG_VERSION=0.1.0
D=${DEPS:?locked SDK dependency directory}
SDK=${SDK_RLIB:-$(find "$D" -maxdepth 1 -name 'libproteus_extension-*.rlib' -print -quit)}
JSON=$(find "$D" -maxdepth 1 -name 'libserde_json-*.rlib' -print -quit)
RUST=(rustc +1.95.0 --edition 2024 -Dwarnings -L "dependency=$D" --extern "proteus_extension=$SDK" --extern "serde_json=$JSON")
for v in before after stack-before stack-after; do
  "${RUST[@]}" --test "$v/packages/context/src/main.rs" -o "$v/stock"
  "$v/stock" > "$v/stock.log"
  cp fixture.rs "$v/"
  "${RUST[@]}" -C opt-level=2 "$v/fixture.rs" -o "$v/fixture"
  "$v/fixture" oracle > "$v/view.ndjson"
  "$v/fixture" counts > "$v/counts.txt"
done
cmp before/view.ndjson after/view.ndjson
cmp stack-before/view.ndjson stack-after/view.ndjson
python3 - <<'PY'
from pathlib import Path
def read(v):
    return {k:tuple(map(int,n.split())) for k,n in (l.split(': ') for l in Path(v,'counts.txt').read_text().splitlines())}
for a,b in [("before","after"),("stack-before","stack-after")]:
    left,right=read(a),read(b)
    assert left["none"]==right["none"]
    for k in ("maximum","trigger","both","grouped-both"):
        assert right[k][0]<left[k][0],(a,b,k,left[k],right[k])
PY
