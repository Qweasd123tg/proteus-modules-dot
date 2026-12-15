# Storage: one checked SQLite Conversation file selection (#1008)

Read-only transaction setup and export/diagnostics both selected the existing database independently: resolve the binding, check the scope directory, and validate the selected slot and its files. Use the same checked locator for both. Its implementation now lives with the shared SQLite storage code instead of the private canonical-record adapter. `record_store::sqlite_conversation::canonical_path` retains its public signature and remains a path lookup, not an authenticated read, write authorization, or session admission.

The path checks and their error precedence are unchanged. Read-only snapshots still open a connection and disable trusted schema in a pinned transaction, then run the same schema and content checks. Neither writer admission nor persisted bytes, SQL, permissions, lock/sync boundaries, or digest calculations change. Product Rust +9/−11 (net −2 lines and −92 bytes). No application memory or performance claim.

## Apply and reverse

- Modules `22c3e08835d834ea2f7899c3148742c85d2ef693`: tree `d2163abaecdc406241c59907b3ef2ddb6b9492d2` → `a48b68fa530b1a93a828d28ac0a80de8f123d1c9` → exact input.
- The same patch applies atop Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` with 94 selected Storage/context patches through #1002: `17e791a065ffd7914504404840e6426464b68afb` → `337d2a93371884c98230083cbbafd35fae1db0e5` → exact prior stack. The selected patches match blob IDs at Dot `5338db2e213f985340fdd55a4a977bbcc73a8050`. All 94 reverse to stock tree `ad0bb0adfe25818db4d2ce3a698869889de3d700`; do not apply that stack to current main.

A repeated application is rejected on both bases without modification. Patch SHA-256 `03263a8882f339ed9dc33f108275dee0b938c70323ff544f246e5485bd1c3e7b`.

## Native verification

Rust 1.100.1, 25 existing tests on each of four exact trees, 100 total. Five metadata configurations per tree (default, sealed-only, SQLite+object, object-only, SQLite-only); both candidates built with warnings denied. All 15 RecordStore files per tree match the exact actual Git objects before the overlay and after restoration. The isolated lock uses 92 registry entries from each real Modules lock. Direct compilation links matching cached artifacts with workspace features, including bundled libsqlite3-sys 0.39.1 and exact allocator-api2. No full worker/Core build, HTTP, or GUI run.

A temporary native test checks 18 path cases through the exported locator, the private read-only opener, and the public status API. Missing or malformed paths, non-private roots, invalid sidecars and failure order yield the exact same diagnostics. Real temporary attempt and canonical stores verify live and closed reads, rejection of a foreign status binding even though its physical path resolves, old snapshots pinned across later commits, read-only and trusted-schema settings, and unchanged database bytes on cold reads. Independent Python calculation confirms both exact receipt digests. All four traces match byte-for-byte: SHA-256 `6b673cb6f750b2079d4848e09a7e073b540156d38b87e4dc7eec8dbb1a55b079`.
