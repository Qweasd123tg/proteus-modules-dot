#!/bin/sh
# Execute only exact repository snapshots of the public synthetic Node fixture.
set -eu
CORE=${1:?Core git repo}
MODULES=${2:?Modules git repo}
c=a08def9163b5e82efbce95de0da8e745deb2f4c9
m=43cb54a16c1235235746fcfd50d53aa9f24cce72
stand=$(mktemp -d)
trap 'rm -rf "$stand"' EXIT INT TERM
mkdir -p "$stand/share/hook-process" "$stand/share/adapter" "$stand/tmp"
for asset in worker hooks ports command validation; do
 git -C "$CORE" show "$c:examples/modules/hook-process/$asset.mjs" >"$stand/share/hook-process/$asset.mjs"
done
git -C "$MODULES" archive "$m" hook/claude-command-hooks >"$stand/adapter.tar"
tar -C "$stand/share/adapter" -xf "$stand/adapter.tar"
a="$stand/share/adapter/hook/claude-command-hooks"
python3 - "$a/sdk-pin.json" "$stand/share/hook-process" <<'PY'
import hashlib,json,sys
from pathlib import Path
pin=json.loads(Path(sys.argv[1]).read_text());root=Path(sys.argv[2])
assert set(pin['sha256'])=={'worker.mjs','hooks.mjs','ports.mjs','command.mjs','validation.mjs'}
assert all(hashlib.sha256((root/name).read_bytes()).hexdigest()==sha for name,sha in pin['sha256'].items())
PY
PROTEUS_HOOK_SDK_ROOT="$stand/share/hook-process" TMPDIR="$stand/tmp" node --test --test-reporter=tap "$a/tests/worker.test.mjs" >"$stand/output.tap"
cat "$stand/output.tap"
grep -Eq '^# pass 1$' "$stand/output.tap"
grep -Eq '^# skipped 0$' "$stand/output.tap"
