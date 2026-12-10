#!/usr/bin/env bash
set -euo pipefail
export CARGO_PKG_VERSION=0.1.0
D=${DEPS:?locked dependency directory}
EXTERNS=()
for name in anyhow memchr serde serde_json ureq; do
  libr=$(find "$D" -maxdepth 1 -name "lib${name}-*.rlib" -print -quit)
  [ -n "$libr" ]
  EXTERNS+=(--extern "$name=$libr")
done
R=(rustc +1.95.0 --edition=2024 -Dwarnings -L "dependency=$D")
cat > commands.ndjson <<'JSON'
{"type":"hello","protocol":4,"features":["widgets.badge_preview.v1","widgets.cells.legend.v1"]}
{"type":"render","context":"preview","view":"preview-0","surface":"preview"}
{"type":"render","context":"preview","view":"preview-1","surface":"preview"}
{"type":"close","context":"preview","view":"preview-0"}
{"type":"render","context":"preview","view":"preview-0","surface":"preview"}
JSON
for v in before after; do
  "${R[@]}" "${EXTERNS[@]}" --crate-name proteus_extension --cfg 'feature="http-api"' --test "$v/sdk/src/lib.rs" -o "$v/sdk-test"
  "$v/sdk-test" > "$v/sdk-stock.log"
  "${R[@]}" "${EXTERNS[@]}" --crate-name proteus_extension --cfg 'feature="http-api"' --crate-type=rlib "$v/sdk/src/lib.rs" -o "$v/libproteus_extension.rlib"
  for package in context usage; do
    "${R[@]}" --extern "proteus_extension=$v/libproteus_extension.rlib" "${EXTERNS[@]}" --test "$v/packages/$package/src/main.rs" -o "$v/$package-stock"
    "$v/$package-stock" > "$v/$package-stock.log"
    "${R[@]}" --extern "proteus_extension=$v/libproteus_extension.rlib" "${EXTERNS[@]}" "$v/packages/$package/src/main.rs" -o "$v/$package"
    "$v/$package" <commands.ndjson >"$v/$package-view.ndjson" 2>"$v/$package-stderr.log"
  done
done
for p in context usage; do
  cmp "before/$p-view.ndjson" "after/$p-view.ndjson"
  python3 - "$p" <<'PY'
from pathlib import Path
import json,sys
p=sys.argv[1]
frames=[json.loads(l) for l in Path("after",f"{p}-view.ndjson").read_text().splitlines()]
assert len(frames)==3 and all(f["type"]=="view" for f in frames),frames
assert [f["view"] for f in frames]==["preview-0","preview-1","preview-0"],frames
trace="".join(json.dumps(f["root"],ensure_ascii=False) for f in frames)
assert "\u202f" in trace,p
PY
done
