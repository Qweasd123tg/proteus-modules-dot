# P5 / PR13: full metadata ledger rejects before writing an object

Old native SessionStorage/v2 worker on both JSONL and SQLite rejected the 16 MiB aggregate metadata ledger limit but left an unreferenced new object in storage. The [red fixture](red.json) composes valid distinct tombstone receipt records, observes unchanged active document/receipt/ledger, and checks the extra object. This is separate from the 1 MiB per-document limit.

The patch assembles and checks the prospective ledger before writing object bytes. On success it preserves existing publish order: object first and then atomic ledger; old fingerprints, ETags, receipt replay and collision validation remain. It does not claim crash-atomicity across both files or garbage collection of objects after unrelated I/O failure. No API or privacy changes.

[Four native Rust checks](native-results.log) passed (real envelope at the limit, reading old receipts, reopen/retry and tuple fingerprint). Exact Modules base `514a470985cd13473e3a8b7d5d915c087f1f8f01`, one file patch; actual `session-storage` library compiled with pinned coordinated Core SDK dependencies. The newly compiled phase runs the shared metadata engine, not a new full package build for both backends. The old red comparison uses the real executable. See [inputs](inputs.json) for exact native identity.
