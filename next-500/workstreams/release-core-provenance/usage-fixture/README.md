# Supplemental Portable usage fixture (not shipped; no default-provider or stock smoke change)

`usage_model.py` is a test-only model/v1 process that never accesses the network, credentials, or filesystem. It can request only stock `read_file` for one of four fixed fixture paths. It produces a final reply only after receiving the matching real tool call/result with the expected file marker. It uses the unchanged Core example `component_runtime.py` from `ff5e7a387717cb2b5a049bd44de77ab78d4f89f8`.

`portable_usage_probe.py` expects an independently extracted bundle and an existing exact Desktop source checkout with `scripts/smoke_portable.py`. It creates isolated environment/config/workspace paths, selects only the synthetic fake provider, and inherits stock restricted workflow, tools/sandbox, storage, and model projection. It sends one new session per case, verifies typed live history and history page, shuts down the process, then reopens with a fresh Core process and checks that exact history and journal records remain unchanged. It does not replace or modify the release smoke or write into the bundle. If the inherited restricted profile cannot run (e.g. missing sandbox system dependency), report a blocker; do not change isolation.

## Assembled archive (not run on our stand)

From a shell on the native test host:

```sh
fixture="/path/to/usage-fixture"        # usage_model.py + portable_usage_probe.py
core="/path/to/Proteus-core"
git -C "$core" show ff5e7a387717cb2b5a049bd44de77ab78d4f89f8:examples/modules/component_runtime.py > "$fixture/component_runtime.py"
desktop="/path/to/exact/Proteus-desktop"
archive="/path/to/Proteus.tar.gz"      # change to the actual delivered archive
scratch="$(mktemp -d)"
mkdir "$scratch/relocated"
# Use the release pipeline's normal safe extraction mechanism for the archive.
# For an ordinary tar.gz / tar.xz archive (Python 3.12+):
python3 - "$archive" "$scratch/relocated" <<'PY'
import sys, tarfile
with tarfile.open(sys.argv[1], 'r:*') as f:
    f.extractall(sys.argv[2], filter='data')
PY
python3 -B "$fixture/portable_usage_probe.py" --bundle "$scratch/relocated/Proteus"     --desktop-source "$desktop" --scratch "$scratch"
```

Use a separate stock older Core archive in its own extracted directory with `--old-core` for the negative control: 34 output tokens still known, input/cache keys both absent. The tool reports manifest runtime source provenance; it does not force old/new Core SHA equality or override product pins. For a genuine old→new upgrade, retain and migrate the *same* saved directory separately; this script performs new-process cold reopen, not cross-build migration.

Expected new Core history:

| case | first input/cache | second input/cache | last-row input | last-row cached | output |
|---|---|---|---:|---:|---:|
| weighted | 100/90 | 100/50 | 200 | 140 | 34 |
| unequal | 100/90 | 50/25 | 150 | 115 | 34 |
| missing | 100/90 | 100/unknown | 200 | key omitted, not null | 34 |
| zero | 100/0 | 100/0 | 200 | numeric 0 | 34 |

## Verified scope

`prove_stdio.py` ran the actual Python worker through native newline JSON-RPC v1 (initialize, describe, positive two-exchange cases, refused unapproved path and mismatched tool call ID). Requests, responses, descriptors and usage are encoded/decoded using native Rust canonical DTOs in `wire_oracle.rs`, and the configured metrics use the exact newer Core accumulator and JSON fields. The isolated oracle synthesizes the tool result; the separate Portable driver asks the actual packaged Workflow to produce it. No assembled archive or real provider was run on this stand.

The nonzero `elapsed_ms` duration in `stdio-receipt.json` is from the deterministic Rust oracle. The JSON is evidence for the two-exchange protocol and metrics only. The packaged probe must independently attest its archive before any release use.
