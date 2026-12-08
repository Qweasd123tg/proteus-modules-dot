#!/usr/bin/env bash
set -euo pipefail
bin="$1"
proof="$2"
mkdir "$proof/owner"
"$bin" write-fixture "$proof/owner" > "$proof/writer.json"
database="$(find "$proof/owner" -maxdepth 1 -name '*.sqlite3' -type f -print)"
test -f "$database"
before="$(sha256sum "$database" | cut -d' ' -f1)"
"$bin" read-fixture "$proof/owner" > "$proof/reader.json"
after="$(sha256sum "$database" | cut -d' ' -f1)"
test "$before" = "$after"
find "$proof/owner" -maxdepth 1 -type f -printf '%f\n' | sort > "$proof/files.txt"
test "$(wc -l < "$proof/files.txt")" = 1
python3 - "$proof" <<'PY'
from pathlib import Path
import json
import sys
p = Path(sys.argv[1])
writer = json.loads((p / "writer.json").read_text())
reader = json.loads((p / "reader.json").read_text())
assert writer["pid"] != reader["pid"]
assert writer["written"] == 2 and writer["admitted"] == 3
assert reader["values"] == [5, 11, 5]
assert reader["admitted_without_result"] and reader["unknown"]
PY
printf '%s\n' "$before" > "$proof/database-before-and-after.sha256"
