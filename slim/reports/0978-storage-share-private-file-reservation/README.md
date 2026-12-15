# Storage: share one private-file reservation between sealed JSONL and SQLite (#0978)

Sealed JSONL had its own setup for an exclusive new file while the offline SQLite stage and Conversation shared a separate SQLite helper. Reuse one internal primitive. Each caller still selects exactly the original access: JSONL read/write; SQLite write-only on the reserved file (its subsequent SQLite connection is unchanged). All retain create_new and Unix mode 0600. Only sealed JSONL selects it without both SQLite/object features; the Unix permission call is omitted on non-Unix as before. Lock ownership, parent/layout verification, commit/rollback, SQLite queries and connection flags, synchronization, duplicate/failed creation and recovery remain with their original callers. No new feature, format, API or dependency.

Product Rust +15/−20 (net −5 lines, −77 source bytes); shipped tests unchanged. This is a common invariant, not a measured RAM or latency win.

## Apply and reverse

- Apply `current.patch` to the current Modules `22c3e08835d834ea2f7899c3148742c85d2ef693`: `d2163abaecdc406241c59907b3ef2ddb6b9492d2` → `4a7cf5844302730b7d225d3ab480075e4726b1c0` → exact input.
- The same patch applies to Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` after the 89 selected Storage/context patches through #0972: `97f52066f0402b91fc216a216b6db9bb9645053f` → `0e505f9398e1c98c5f074ea04b7e812364b8e797` → exact prior stack. Validated all 89 input blob IDs against Dot `6cdc6eedf51cc976f278d8a9207d2157215260b3`. The stack also reverses to stock tree `ad0bb0adfe25818db4d2ce3a698869889de3d700`; do not apply it to current main.

Both verified Git-index applications reject a second application without changing the trees. SHA-256 `26ec270c593499fb3c5a5bf64cbd89f0f6aff7a930ade17b36625b1adeb931f8`.

## Native verification

Rust 1.100.1 built each of four exact RecordStore trees with all four declared features for tests and emitted metadata separately for default, sealed-only, SQLite+object, SQLite-only and object-only (20 emissions). All 15 package source/manifest files match their Git objects. The isolated lock retains 92 exact registry entries from each real Modules lock; the prebuilt registry libraries enable a workspace feature superset, including the exact allocator-api2 and bundled SQLite (libsqlite3-sys 0.39.1). Modules pins Core `83040d80a2ed41ba2eca5ea80f5acbc2e08fc9d5`; exact RecordStore doesn't depend on Core. No full Modules/Core, packaged worker or GUI build. Verified cfg selection for all 16 feature combinations from the exact module expressions against Rust's Linux and Windows target cfg values for both base/variant pairs. No installed Windows std, hence no Windows compile/run claim.

- 17 existing tests passed on each version (68 total): stage rollback and swallowed-error handling, cold reads/invalid stage format, pinned snapshot, sidecars, exact retries, ownership/pending/absence, canonical genesis and reopen, owned staging cleanup.
- One extra native witness on each version checked four deterministic cases in all three formats. Per version: 12 files with mode 0600 and 12 existing-file refusals (no content change); eight missing-directory errors without creating the absent parent; eight complete JSONL snapshots with independently reconstructed seal and exact bytes; four staged receipts and four terminal BLOBs with independently recomputed SHA-256. All three formats reopen and read the original body. Complete file hashes from both SQLite paths were also compared.
- All four traces are byte-identical, SHA-256 `1a534725c4762a100362c5a87f111e4122f851a56414bf1ecd28f3db13e778d8`. The witness was a temporary test-only overlay, removed before source-tree re-verification.
