# Desktop: materialize only surviving tag edits

Base: Proteus-harness/Proteus-desktop `97b0cf76ef8d664cb888bf399030db1a493a71ac`. Dedup: Dot `dedaf9bb3d1803386c0af28cc332396aa99ed65d`. Patch: `desktop-materialize-only-surviving-tag-edits.patch` (SHA-256 `24638baee75d2a3e4f919861d304a1010b613b8749ed9a771ae4ca42991aae31`). `git apply --cached --check --whitespace=error` passes on a private index of the exact base. Dot #0137 (captions) already reverse-applies cleanly there; #0546 indexes suggestions and does not touch the reducer. No upstream changes.

The ordered-tag reducer is used by both schema settings and behavior-mode lists. It duplicated every stored JSON value before checking whether an edit made sense, even copying a value just to delete it. Now an invalid index/type, an already-present suggestion, and a move leaving equal occurrences in the same order produce no replacement array. A deletion copies only the two surviving slices, and an actual move rotates the affected span of the new array. The schema, stale-edit checks, manual duplicate support, suggestion rules, order, and persistent representation are unchanged.

**Verification:** 4/4 direct native Rust tests on base and on patch, Rust 1.100.1, real serde_json values and Proteus ConfigField. The differential test checks **87,682** edits against the unmodified reducer on arrays of length 0–5 including duplicates, Unicode, empty strings, numbers, nested JSON, both directions, append-at-end and out-of-range positions (including usize::MAX). The original input stays intact. Exact `SettingsView::apply_tag_edit` and `apply_behavior_tag_edit` method bodies exercised: current vs stale draft, inherited values, equal duplicate moves, valid reorder/remove, mode list commit. UI, draft container and final write/notification use inert test adapters. One upstream reducer test ran unchanged.

Single-threaded allocator probe around the reducer alone, excluding creation of inputs and edit:
- 1,024 × 1 KiB saved string values: duplicate suggestion, reorder of equal occurrences, and invalid remove each went from **1,025 allocation/reallocation requests / 1,122,304 bytes to zero**.
- Removing a 1 MiB middle string from a three-value array: **1,048,802 → 154 requested bytes**; both short survivors match.

These are cumulative allocator requests of an isolated operation, not GUI frame time, process RSS or real-world input-size claims. No window, full Cargo suite, Portable build, or disk persistence run.
