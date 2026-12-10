# Release the decoded metadata ledger before its durable writes

Modules `da2899f32b4f15811c509d261d78d6f4717ea643`; Modules lock pins Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Dedup: Dot `208e33dc0936320075b3bd8d3ae337fc83ab4e81`. Unchanged metadata.rs SHA-256 `ff38ef8fe47f8207c437ce24e2908ad010cac11760adb743bcd7bc8ff1a73bf3`.

A successful metadata compare-and-swap has serialized the new ledger and enforced its 16 MiB size limit before performing any durable write. At that point no code reads the original decoded BTreeMaps of documents and operation receipts. Drop those maps before writing and syncing the object and ledger rather than keeping them alive while storage I/O may block. This also applies when an existing object is reused, or a tombstone needs only a ledger write. The encoded bytes and the returned document stay live. The same checks and atomic writes occur, in the same order; an object is still published before a ledger that references it.

This changes the lifetime of existing allocations, **not the number of allocations**. No gain in whole-operation peak worth claiming: the decoded and encoded ledger still overlap during serialization. No allocation or latency saving claimed on the already-committed retry path (#0576). No new dependency, file or format.

## Verification

Rust 1.95.0, Linux x86-64, standalone native test binary. Compiled the exact metadata implementation, its RecordStore object I/O (including fsync and rename), the selected Core metadata DTO/size limit and checked-map implementation, against Cargo.lock versions of anyhow, ring, serde, serde_json, uuid and tempfile. No product data. The one stock test requiring the entire service fixture was not compiled. Three other metadata tests, one underlying I/O test and two dedicated witnesses passed on both stock and patched source **6/6**; one additional metered test passed on each. After stacking on #0576 + #0611, functional tests passed **7/7** for both the stack and stack+candidate, and the additional metered test passed on each.

- Tested new object creation, reuse, tombstone, successful retries, etag conflict, rejection by the 16 MiB cap, malformed unused receipts and actual filesystem permission failure while publishing a new object. Previous ledger bytes stayed unchanged on failure. Four seeded ledger sizes yielded the same combined hash of ledger bytes across both implementations: `c8d61a4d5aee6d0b053751b686ee369e036e373216b72d58981dc3a603e81dba`.
- In the separately metered binary, the identical sampling hooks on both sides recorded **live allocated heap bytes above the pre-call baseline immediately before the real file sync_all**, after write_all. Isolated successful create with a 128 KiB JSON string, plus synthetic old delete receipts. Path-dependent/test-local bytes, not PSS, throughput, disk usage or total peak.

| Existing receipts | Object fsync, stock → changed | Ledger fsync, stock → changed |
|---:|---:|---:|
| 0 | 265,602 → 263,469 B | 3,346 → 1,213 B |
| 250 | 387,034 → 327,981 B | 124,778 → 65,725 B |
| 8,192 | 4,246,914 → 2,359,597 B | 3,984,658 → 2,097,341 B |
| 65,536 | 32,132,122 → 17,039,661 B | 31,869,866 → 16,777,405 B |

For 65,536 old receipts the two sync points each retain 15,092,461 fewer bytes (14.39 MiB); the complete call still peaks at 32,132,174 versus 32,131,990 bytes. Reuse and delete reduced the corresponding ledger-sync sample as well; no object was rewritten. Alloc/realloc counts and total requested bytes remained equal in each pair.

Rustfmt and standalone forward/reverse git apply checks passed; the ordinary patch also applies unchanged after #0576 and #0611. Full Cargo workspace, worker process, GUI, app PSS and storage timing were not measured.
