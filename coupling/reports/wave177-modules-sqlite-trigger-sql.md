# SQLite projection checks compare trigger SQL in the row

Modules `88752e1cf65040e5c4753a39fc2e8d2ee151ebba`, Core contracts pin `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`, Dot dedup `b350c148625a4a945a03a7dbb8eba36225f4061a`.

The journal checks the definition of three invalidating triggers before it trusts a projected head. It used to copy each complete SQL definition out of SQLite into a new String, compare, then discard it. The shared private helper compares the borrowed text inside the row, and falls back to the old typed conversion for invalid SQL types or invalid UTF-8 so rusqlite still identifies the column and exact error. The session-identity check uses the same helper instead of retaining another implementation of this convention. The three trigger queries, byte-for-byte comparison, their order, missing-trigger behavior, schema and revision checks, digest validation, transaction boundaries and fallback behavior are unchanged. Nothing is memoized between reads or transactions.

**One patch, two source contexts; apply just one.**
* Standalone exact upstream: SHA-256 `3e444a1c95a8bea9483e1bfa1b1fbe72233cf6d864e61b536a312ef3b2cfb7ee`.
* Dot cumulative, including #0662: SHA-256 `6c36e51232090bc6d47c4d0f073d0d25f1fb436fac9c5bec2f09c810eff067fa` (tested with #0662 + #0773 + #0785 + #0803). That series had already fixed the one-time identity allocation; credit here is for the three trigger-string copies, not for reapplying #0662.

## Bounded evidence

Rust 1.95.0 targeted native harness with in-memory SQLite and SYNTHETIC journal DTOs; real pinned SQLite schema/trigger probing, real production transaction/insert/advance/read_head functions, real payload bytes and SHA-256. Excerpts from the source, rusqlite 0.41.0; SHA2 0.11.0 small group rebuilt offline matching Cargo.lock. Not the complete worker, disk benchmark, Cargo workspace, Desktop or wall-clock test.

* Native **5/5** in each of four arms: stock, standalone patch, cumulative before, cumulative after. **89** common comparison rows (outputs and errors) matched. All 27 combinations of missing/correct/changed definitions of all three triggers were tested in the presence of an unrelated extra trigger. Only three exact definitions admitted the projection. 100 consecutive real transactions verified the stored payload, head revision and digest; error outcomes, missing heads, invalid schemas and rollback coverage included.
* On separate inert scalar queries, ordinary and changed text, case, whitespace, Unicode, embedded NUL, BLOB, NULL, integer, real, invalid UTF-8 and bad column index matched the original typed conversion; no rewriting of SQLite's own schema was needed to exercise these error paths.
* In a 64-append synthetic sequence after one unmetered warmup: Rust allocation/reallocation requests, **cumulative 576 → 384**, requested bytes **60,032 → 41,984**. In 64 read_head calls on the same head: **384 → 192**, requested bytes **31,360 → 13,312**. Both remove three String copies / 282 requested bytes per successful head check. These are cumulative bytes requested from the Rust allocator, not RAM freed, SQLite-internal allocations or a user-visible speed claim.
* Standalone, the same append measurement was 704 → 448 calls (also removes the single session identity copy already covered by #0662). Standalone reads 448 → 256. Both patch variants apply forward/reverse; Rust formatting checked. Authority of the writer and actual data stored are unchanged.
