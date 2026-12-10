# SessionStorage: resolve a pinned read handle once

Base: Proteus-modules `da2899f32b4f15811c509d261d78d6f4717ea643`.
Cargo.lock pins Proteus Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`.
Compared with Dot `9a08117da918a3994897bcf5050d367da42c39fa`.
Scope: a single private file, `storage/session-storage/src/service/views.rs`.

`ReadUsage` and `ReadModelContextBeforeTurn` already validate the complete pinned identity before consulting the resident writer. When that writer cannot supply the projection, they previously looked up the same snapshot ID and compared the potentially long full identity again. The table cannot change during either operation: the service owns an exclusive borrow and the checks in between do not edit it. The new helper borrows just the snapshot table; the fallback uses its already-checked entry directly. Other entry points use the same helper through their existing method. No new cache, lock, ABI or format. Usage's locator check calls the same function as the old one-line State wrapper.

What is *not* skipped: first complete identity equality, source-version check, writer revision and digest, locator resolution, external source and blob checks on the applicable path, cancellation, storage fold including admissibility. The optimization is one in-memory lookup and equality comparison per fallback, not one less journal scan. The resident fast paths do not save a lookup.

## Verification

- Rust 1.95.0 targeted native differential harness: the actual two route bodies, checked-lookup code, source-version predicates and Core snapshot/session/revision types extracted from the pinned Git blobs. Standard HashMaps and pinned Serde/UUID/anyhow artifacts; Cargo.lock source/version checked. Inert dependency fixtures represent the source version, writers, filesystem/blob checks and journal folds; they record results/ordering. No live backend.
- 43,008 cases (2,048 fixture states × 3 read/cancel combinations × 7 handle variants). Valid/expired IDs, mismatched session ID/key, revision counters/fingerprint, older writer, absent head/fold, different source, failures, invalidated blob stamps, cancellation and out-of-scope turn. Outcomes and validation-call traces are byte-identical; SHA-256 both: `56950b57f1e3b4eaa8562c9dbbaa19524c87b0f2832503162647c8d9deb89414`. Explicit removal and replacement of a pinned handle also reject. Unmetered 2/2 on both arms.
- Separate lookup counter at the actual HashMap access: 1,024 nonresident usage plus 1,024 nonresident before-turn reads: **4,096 → 2,048** handle-table lookups. Metered 3/3 both arms. This does not count writer-map/lookups elsewhere.
- `git apply --check` against exact base and `rustfmt +1.95.0 --edition 2024 --check` on the modified file passed. Not a full Cargo/JSONL/SQLite/HTTP/UI run; no timing, PSS or startup claim.
