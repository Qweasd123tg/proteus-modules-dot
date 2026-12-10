# SQLite: distinguish a checked projection head from a history cursor

Modules base: `88752e1cf65040e5c4753a39fc2e8d2ee151ebba`; Core contracts lock: `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`; Dot dedup base: `dedaf9bb3d1803386c0af28cc332396aa99ed65d`. Source patch SHA-256: `7a4d9d5d913cad41c410face91bb792d8a749791b88dc759c3bf590d832138fa`.

The indexed SQLite history-tail endpoint only needs a checked projection head and its pinned read transaction. It used to manufacture a full replay cursor through a temporary prefix hint, check its optional fields, then discard the cursor. Split out the head lookup. The normal snapshot still gets a cursor; indexed display now creates one only after its restore and staging succeed. The original snapshot-at-start initialization is shared between plain and projected paths. No changes to the head query, validation, transaction, schema, hash, budget, order or cancellation rules. The indexed extent comes from the checked head: read_head assigns revision.session_seq from the same physical end used in its query.

## Result

Exact production entry excerpts, tested as native Rust with on-disk SQLite WAL and inert rows. Rust 1.95.0; rusqlite 0.41.0 and SHA-256 0.11.0 validated against Cargo.lock (only the small SHA dependency group was built). Native checks **3/3 stock, 3/3 standalone, 3/3 after #0662 + #0773 + #0785**. Fifteen common tail/lookup outputs, including errors, were identical in all three arms.

* Cold read with a replace at sequence 2 returned [2, 3]. Matching cache returned empty + hit, stale fingerprint/revision/key did not. Cancellation on a hit had no extra check; a miss returned the original cancellation error.
* No file, conflicting JSONL, foreign identity, absent trigger, changed fingerprint, invalid SHA state type, missing head and absent SQL table produced identical results for indexed snapshot/tail/display. Zero display budget did not hide upstream errors.
* Returned snapshots started at row zero with the full checked extent, full fingerprint, empty running SHA and original transaction. After a second connection deleted row 3, it saw two rows while the live snapshot still read three through its pinned connection.
* Plain cold, hinted partial, shortened journal and absent-connection cases also retained the original snapshot fields and error behavior. Display branches exercised SQL staging/restore with fixture DTOs and row budgets 0, 1, 2, 3 and 100.

Rust allocator calls of **exactly 64 bytes** in a single successful read: cached indexed tail **4 → 2**, indexed snapshot **4 → 3**, including normal head lookup. Not a measure of SQLite's private allocations, total allocation volume, process RAM or time saved. The latter route still needs its own cursor identity. No new unconditional work for a missing/mismatched head.

Checks used the pinned source for the three indexed entry points, physical rows, schema/trigger checks, head decoding, restore/stage/tail SQL, and public revision/cache DTOs. Synthetic journal/semantic DTO, staging sink, and limited snapshot trait stood in for the remaining application; no full storage-crate suite, worker, Desktop, or Portable run. Patch applies forward/reverse and rustfmt check passed. No database files or production repositories modified by this patch preparation.
