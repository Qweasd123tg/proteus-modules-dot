#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
for stage in before after stack-before stack-after; do
    "bin/$stage-tps" <preview.ndjson >"$stage/preview.ndjson" 2>"$stage/preview.stderr"
    test ! -s "$stage/preview.stderr"
done
python3 - <<'PY'
from pathlib import Path
import json
reference=None
for stage in ("before", "after", "stack-before", "stack-after"):
    raw=Path(stage,"preview.ndjson").read_bytes()
    if reference is None: reference=raw
    assert raw==reference,(stage,len(raw),len(reference))
    trace=raw.decode()
    frames=[json.loads(row) for row in trace.splitlines()]
    assert all(row["type"]=="view" for row in frames)
    assert [row["view"] for row in frames]==["preview-a","preview-b","preview-a"]
    assert trace.count("48,0 TPS")==6
    assert trace.count("5,0 с")==3
PY
sha256sum {before,after,stack-before,stack-after}/preview.ndjson
