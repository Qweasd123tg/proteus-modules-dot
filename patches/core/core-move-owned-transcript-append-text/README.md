# B66 Core: move one owned text part while restoring a transcript

Standalone owner: Proteus-core 5f47abc619b0086c0a09ab52d82eb2e65f59977a.
Patch: `candidate.patch`, journal rendering only. Source exports are `journal.{before,after}.rs` and `source.{before,after}.rs`.

Ordinary non-staged fallback already owns a separately decoded JournalRecord
on the last rendering pass. Reuse the existing staged helper for HistoryMutated
Append so a single visible plain text part whose capacity equals its length
can become a display row without cloning. Any excess capacity is still shed
by the old borrowed copy, and multi-part, non-text, reset, checkpoint, and
compaction-visibility paths retain their earlier rendering behavior. Append
itself did not reset the display or hide compactor provenance. Part identity,
scope/whitespace checks, message ID, role, timestamp, live-turn skip, and the
order of all output remain unchanged. Source scans, snapshot/revision checks,
journal writes, permissions and tool execution are untouched. No new config,
result schema, or scratch owner.

## Evidence

`run.sh` exports unchanged source pieces from the pinned Git object and links
the exact ordinary final scan and display row builders from both variants on
warmed pinned Rust dependencies. It omits SessionStore/RPC wrappers and
injects a repeatable in-memory scanner decoding real JournalRecord JSON.
The staged typed path receives synthetic owned records, not a staged file.
40 tests pass (18 source/row/timestamp tests on each side, the unchanged dense
wire test, and three differential tests). There are 400 paired byte and text
capacity comparisons across mixed roles, phases, whitespace/empty, Unicode,
repeated IDs, scope, multiple parts, reset and live turn. Six injected late
scanner errors and two malformed JSON paths match without exposing partial
rows. Existing checked source tests cover rehosting, clock stepping, hosted
tool dates, reasoning/citations/images, and interrupted status.

Both causal (two-pass) and general (four-pass) ordinary renderer fixtures:

| Fixture | Peak requested live bytes, old → new | Removed requests |
|---|---:|---:|
| One exact-capacity 1 MiB text | 2,101,697 → 1,053,121 | 1 (plus a 4-byte seed in the causal fixture) |
| 128 exact-capacity, 8 KiB texts | 2,413,768 → 1,365,192 | 128 (plus the causal seed) |
| One oversized donor (1 KiB spare) | 2,102,721 → 2,102,721 | 0 |
| 128 oversized donors (1 KiB spare each) | 2,544,840 → 2,544,840 | 0 |

Result-live bytes and capacity are identical for each pair. Counts are local
Rust allocator requests, not process RSS, PSS, native Desktop, full Core or
Portable performance. The temporary native executable (~14 MiB) was removed.

`coapply.sh` uses isolated Git objects/index. Standalone and both orders with
#1476 + B43 strictly apply, with equal combination trees. Whole b66start
queue goes from e53bab5da500b84023a93ee57f6fd85ad58b7246 to
5a185017126b902f26dce4bf19ece9c76b00582a. No queue modifications or publishing.

Применение: git am 0001-core-move-owned-transcript-append-text.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: cf89edc30e8282f8465c4e2fe82968989246ef0d
Дерево: b6784fa08cbd667126ca8604d546816d4238bbc9
