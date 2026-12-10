# W172 — borrow the SQLite projection hash-state blob for decoding

Modules `88752e1cf65040e5c4753a39fc2e8d2ee151ebba`; Core contract lock `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`; dedup against Dot `457621d6c5071dcee7d32bfe8ba2b210fa71a855`. One independently applicable patch, also tested after #0773.

**Change:** SQLite projection heads store a serialized SHA-256 context. Previously each projected read or validated append copied the whole SQL blob to an owned Rust Vec, even though the decoder accepts only one fixed width. Decode inside the row callback instead, using a small FromSql type. The ordinary Row::get type error for a non-blob remains unchanged; invalid lengths/encodings remain optional projection misses, and a later column error still wins over a malformed blob. No changes to the SQL, transaction boundaries, fingerprint verification, format, journal or fallback rules.

**Native A/B:** on 16 ordinary head reads, 16 Rust allocations requesting 104 bytes each became zero such allocations. As a separate boundary witness, 16 reads of a synthetic wrong-width 4 MiB blob went from 16 Rust allocation requests of 4 MiB to zero; all remained misses. This does not measure/remove SQLite's internal memory and is not a reduction of 4 MiB per normal read, an app RSS measurement, or an end-to-end timing claim.

Three focused Rust tests passed on stock, patched and after #0773. Across the arms, 27 recorded outcomes (including exact error text) matched: 16 ordinary/optional/error append cases, 10 direct head read cases, and the digest of 100 real SQLite append transactions. The transactions read/advanced a contiguous indexed revision and produced the same final hash. Covered Text/Integer/Real instead of a blob, empty/short/full-width unusable states, competing column errors, incorrect fingerprint, missing/incompatible triggers, and unchanged rollback. #0773's single writer-schema probe remains intact when stacked.

Used the pinned real `Sqlite::append_record`, record-store append/queries, head read/write, projection advance/save and SHA-256 state implementation; minimal inert record/fold DTOs and an in-memory database, not the entire storage service. Pinned dependency versions checked; only the SHA2 dependency group built offline. Forward/reverse/after-#0773 apply checks and rustfmt passed. Full Cargo workspace and Desktop not run.

Patch SHA-256: `8e9778fd064d92cb7e13f2f3fbaf43496fe8c0bca5c1293cb0a72b2a735a31ab`.
