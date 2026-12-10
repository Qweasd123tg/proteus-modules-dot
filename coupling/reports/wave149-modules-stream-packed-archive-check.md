# Verify already-compacted JSONL archive payloads without expanding them

Modules `da2899f32b4f15811c509d261d78d6f4717ea643`; locked Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Dedup: Dot `01e977a44a169450fa379f3ba972f4fa5b3d1f85`. This is archive maintenance, not chat startup.

A repeat compaction of a JSONL archive used to rebuild each already-compacted attachment in a contiguous buffer, validate it, then discard it because there was nothing to rewrite. Use the existing streaming verifier for this decision; it reports plain or chunked only after the expected size and hash checks succeed. The stream checks each unique file and the ordered whole payload; repeated chunks reuse their first observed bytes until their last occurrence, just as before. Reporting the expected byte count is therefore reporting a verified length. A valid plain payload still follows the same pack, compare and atomic-replacement path. No journal schema, lease, I/O limit or public API change. The verifier sizes its reusable read buffer to the smaller of 64 KiB and the entire declared payload so that a 16 KiB valid manifest doesn't need 64 KiB.

## Direct native checks

Rust 1.95.0, Linux x86-64. Exact full `compact_jsonl_archive`, blob codec, RecordStore object I/O, session identity and real POSIX writer lease compiled with pinned library versions. Terminal `StorageService::prime_catalog` was replaced by a no-op in the witness, so this does **not** verify the full service, final catalog priming, HTTP, GUI or PSS. No user archives or live agents. Functional **11/11 on each arm**, plus one separate metered test on each.

- 48 cases: three content layouts, raw and already-packed forms, lengths 0, 127, 16,383, 16,384, 65,535, 65,536, 65,537 and 300,000. Two archive runs each; duplicate references counted once, inline rows ignored, journal bytes unchanged, stored payload restores to original, reports and file hashes matched. Digest of reports and stored-file hashes: `412d070dbc90811ea7c0a6819db8db28e93f11a10c9da465b1964bd0b8d9ffd4`.
- Existing codec tests cover unique/repeating chunks and bounds. Nine deliberately invalid manifests, contents or lengths produced exactly the same error strings; a missing chunk and a held real writer lease were still rejected. Damaged fixtures weren't rewritten. The other production caller, `ExternalWitness::reauthenticate`, was compiled from the exact source and exercised on matching/different rows and corrupted raw/packed bodies. The crate-private return type now identifies the storage format; this caller still discards it and returns the same bool.
- Peak additional **live heap requested from the allocator** over successful archive compaction (final service priming omitted). Same temporary on-disk layout, separately compiled arms, counting enabled only for the call. No elapsed-time or process-memory claim.

| Synthetic archived payload | Peak bytes, stock → patch |
|---|---:|
| 8 MiB already packed, all distinct full chunks | 8,430,730 → 101,550 |
| 8 MiB already packed, one repeated chunk | 8,418,174 → 95,250 |
| 8 MiB already packed, four interleaved chunks | 8,418,454 → 292,122 |
| 1 MiB raw, first compaction | 3,159,610 → 3,159,610 |
| 4,000 bytes raw | 16,926 → 16,926 |
| 16,384 / 65,535 / 65,537 bytes already packed | 25,854 / 75,005 / 75,263 → 26,002 / 75,153 / 75,410 |

Tiny manifests here incur 147–148 extra peak bytes from bookkeeping. A schedule with many long-lived repeated chunks can retain more than this example; it is not a fixed 100 KiB cap. The unique 8 MiB fixture made **187 → 188** allocation/reallocation calls but requested **8,465,569 → 138,613** bytes cumulatively. No speedup or whole-product peak is inferred.

Rustfmt and forward/reverse `git apply --check` passed. Full workspace Cargo, whole storage service and portable suite were not run.
