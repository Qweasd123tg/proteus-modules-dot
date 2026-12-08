#!/usr/bin/env bash
set -euo pipefail
bin="$1"
proof="$2"
mkdir "$proof/owner"
"$bin" admit-fixture "$proof/owner" > "$proof/admit.json"
"$bin" retry-fixture "$proof/owner" > "$proof/retry.json"
database="$(find "$proof/owner" -maxdepth 1 -name '*.sqlite3' -type f -print)"
test -f "$database"
before="$(sha256sum "$database" | cut -d' ' -f1)"
"$bin" read-fixture "$proof/owner" > "$proof/read.json"
after="$(sha256sum "$database" | cut -d' ' -f1)"
test "$before" = "$after"
find "$proof/owner" -maxdepth 1 -type f -printf '%f\n' | sort > "$proof/files.txt"
test "$(wc -l < "$proof/files.txt")" = 1
python3 - "$proof" <<'PY'
from pathlib import Path
import json
import sys
p = Path(sys.argv[1])
admit, retry, read = map(lambda name: json.loads((p / name).read_text()),
                        ("admit.json", "retry.json", "read.json"))
assert len({admit["pid"], retry["pid"], read["pid"]}) == 3
assert admit["created"] and not retry["retry_created"]
assert admit["original_id"] == retry["retained_id"]
assert admit["original_id"] != retry["next_id"]
assert retry["next_created"] and retry["different_input_rejected"]
assert read["initial_admitted"] and read["candidate_missing"] and read["second_result"] == 11
PY
printf '%s\n' "$before" > "$proof/database-before-and-after.sha256"
