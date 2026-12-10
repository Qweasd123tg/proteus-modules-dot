#!/usr/bin/env bash
set -euo pipefail
export CARGO_PKG_VERSION=0.1.0
D=${DEPS:?locked SDK dependency directory}
SDK=${SDK_RLIB:-$(find "$D" -maxdepth 1 -name 'libproteus_extension-*.rlib' -print -quit)}
JSON=$(find "$D" -maxdepth 1 -name 'libserde_json-*.rlib' -print -quit)
RUST=(rustc +1.95.0 --edition 2024 -Dwarnings -L "dependency=$D" --extern "proteus_extension=$SDK" --extern "serde_json=$JSON")
cat > preview.ndjson <<'JSON'
{"type":"hello","protocol":4,"features":["widgets.badge_preview.v1","widgets.cells.legend.v1"]}
{"type":"render","context":"preview","view":"preview-a","surface":"preview"}
{"type":"render","context":"preview","view":"preview-b","surface":"preview"}
{"type":"close","context":"preview","view":"preview-a"}
{"type":"render","context":"preview","view":"preview-a","surface":"preview"}
JSON
for v in before after stack-before stack-after; do
  "${RUST[@]}" "$v/packages/context/src/main.rs" -o "$v/context"
  "$v/context" <preview.ndjson >"$v/preview-wire.ndjson" 2>"$v/preview-stderr.log"
  test ! -s "$v/preview-stderr.log"
done
cmp before/preview-wire.ndjson after/preview-wire.ndjson
cmp stack-before/preview-wire.ndjson stack-after/preview-wire.ndjson
python3 - <<'PY'
from pathlib import Path
import json
for v in ("after","stack-after"):
    trace=Path(v,"preview-wire.ndjson").read_text()
    frames=[json.loads(row) for row in trace.splitlines()]
    assert all(row["type"]=="view" for row in frames)
    assert [row["view"] for row in frames]==["preview-a","preview-b","preview-a"]
    assert trace.count("Свободно 45\u202f600 · Автокомпакт 56\u202f000")==3
PY
