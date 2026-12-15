# Files extension: retain the typed document mode

A document choice used to get classified when it was saved as a `Cow<str>` and again while rendering. Built-ins were recovered with a special lifetime conversion; opaque modes went back to the table after refresh and were parsed a second time. The existing mode enum now owns the retained value. Only unknown labels carry an owned string; their spelling (including empty and non-ASCII values) still identifies their own cache bucket. Refresh still precedes borrowing the displayed selection, and the refresh exception is still exactly Diff. Toolbars use the same canonical key projection, with the existing File appearance for opaque modes.

This removes one duplicate classification and the second display lookup for opaque modes: **+57/−75 production lines**. An explicit File selection is still stored and migrates on rename, including over a previously selected Diff. A repeated opaque choice and its rename preserve the exact owned label allocation. File/source alternate revalidation rules, separate diff route, active/hidden read deadlines, and sibling/session ownership are unchanged. No command, access, SDK, persisted disk data, or HTTP changes. No app memory/latency claim.

## Choose one patch, not both

The latest tree and archive have different reply renderer signatures because #0808 is already in the archive. These are alternative versions of **the same logical change**, tested against the exact trees below. Do not apply the archive version after the latest version, or vice versa.

| Source | Patch | Before | After |
|---|---|---|---|
| Latest Extensions `cb20fdc002bda77c44e9e1041b15c18b7e4bd4f5` | [ready patch](../../ready/0877-extensions-files-retain-typed-document-mode.patch) | `7914ffb417a3af972b70388800ad880877285366` | `9cc7494667ef83cc18418fa0736268b2f967be7c` |
| Historical `a9a1b478530104319ee2ade4dd09c912d23bab68` + 75 applicable published Extensions patches from Dot `cb78bd318abc14ec1cc026eecc8ff57e8052f46b` (through #0871 for this repo, no optional fixes) | [archive-only alternate](../../fixups/0877-extensions-files-retain-typed-document-mode-archive.patch) | `372cd3c5399787f367a8b1c7968ea61d589e0ec6` | `d9c3fb9c1034b829c2c10a84195eb3be295e13fb` |

Whitespace-strict exact apply/reverse and tracked working tree check. The bare historical checkout lacks the typed mode introduced by #0746 and was not claimed as a base.

- Latest SHA-256: `8f3f9fbb48fdd1b7ad414e5a9a2834b954f195fda8e761179af4a8c219cdd315`
- Archive SHA-256: `fc5c97fa4688caac2cce146064732b5141942e76f9e5ff817be7fe3000e1ebbb`

## Evidence

- Rust 1.100.1, offline locked build and formatting; **320/320 native tests** total (79 package tests + 1 real stdin/stdout integration per binary). Includes the retained label pointer, explicit File replacing an earlier mode, rename and sibling retention. No new native test executable or crate dependency.
- Two runs on each of four exact Files binaries. The published [document flow](../0808-extensions-files-decode-preview-reply-once/wire.py) gave 15 exact worker frames and nine read requests per run, including both nonempty opaque and empty labels, an attempted stale wrong-path switch, local Markdown source reuse, and independent sessions. Trace 10,985 bytes, SHA-256 `2e6d74b93596a8eac31723cca407234ce666d86fc71ee2328233a58798623bc2`.
- The [delayed read flow](../0808-extensions-files-decode-preview-reply-once/delayed.py) again forced a late file reply behind the accepted diff without that reply changing the view. Six exact frames and three GETs per run, 3,179 bytes, SHA-256 `b5dc62315abc90f0e0af61a5ce3b012678117f974343b47396c3e6aff051d7fd`.
- The [loopback mutation envelope oracle](../0859-extensions-files-build-mutation-envelope-once/envelope-wire.py) also kept eight mock POST bodies and nine observable outcomes identical per run (1,835 normalized bytes, SHA-256 `f3f778a9f2a86a88448cdd5a69c3aac0acc60b626dbc33102d9000d0f4531476`). Includes open after create, rename by old address, and mock conflict/gate. No operation touched a real workspace.
- Eight stock Files wire runs passed their assertions. No whole GUI, real Core, or production backend was run.

To repeat from each chosen tree, before and after its corresponding patch:

```sh
cargo fmt --check -p extension-files
cargo test --locked --offline -p extension-files
cargo build --locked --offline -p extension-files
binary="${CARGO_TARGET_DIR:-target}/debug/files"
python3 -B /path/to/0808-report/wire.py "$binary" /tmp/files-mode-trace
python3 -B /path/to/0808-report/delayed.py "$binary" /tmp/files-mode-delayed
mkdir -p "$RUNNER/files/bin"
cp "$binary" "$RUNNER/files/bin/"
cp packages/files/extension.json "$RUNNER/files/"
python3 -B /path/to/0859-report/envelope-wire.py "$RUNNER/files" tests/wire.py
python3 -B tests/wire.py --wire --packages "$RUNNER"
```
