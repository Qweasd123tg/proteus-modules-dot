# Storage: one ordered identity for Conversation bindings (#0972)

The private SQLite adapter listed the four database UUIDs independently when admitting a path, inserting a head, comparing a persisted head and framing row digests. These uses now consume one private ordered projection: scope → log → session → generation. It is distinct from the three operation-owner IDs in #0960. The operation key still follows the four coordinates, before the base revision and base seal; the terminal and canonical hash domains remain separate. Each UUID column is still read only while the preceding comparisons succeeded. Sequence and revision are still fetched even on a UUID mismatch, preserving the error order.

No public API, format, schema, SQL text, locking, commit, fsync or recovery change. No extra heap cache or wrapper. Product Rust +18/−24 (net −6 lines, −112 source bytes), no shipped test changes. This prevents drift between four uses; it is not a measured speed or RAM gain.

## Apply once and reverse

- Current Modules `22c3e08835d834ea2f7899c3148742c85d2ef693`: `d2163abaecdc406241c59907b3ef2ddb6b9492d2` → `e72eab9f3fcdcc378d13a00b7b8928a27e642574` → exact input.
- Historical Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` after 88 selected Storage/context patches through #0960: `4c1745cb6176b974d6474d9f722569dd74e770a0` → `97f52066f0402b91fc216a216b6db9bb9645053f` → exact prior stack. The 88 blobs match Dot `82b9ba50671535ed04dca64cf154ce2d1611b5e8`; the stack also reverses to stock tree `ad0bb0adfe25818db4d2ce3a698869889de3d700`. Do not apply that chain on current main.

The same patch works for either input. Git checked whitespace and rejected double application with no tree changes. SHA-256 `ebbf9a70a4f7845f76aac0c2fa6588db7a90be9617ed25c52081df2336162f8b`.

## Native verification

Used Rust 1.100.1 directly on each exact RecordStore tree, with all four declared features for tests and no features for metadata. All 15 package files, including stock tests, matched their Git blobs before and after the test-only overlay. All 92 registry entries in the isolated lock match both real Modules locks; the prebuilt registry libraries enable a workspace feature superset, including the matching allocator-api2 entry, with bundled SQLite from libsqlite3-sys 0.39.1. The actual Modules pin is Core `83040d80a2ed41ba2eca5ea80f5acbc2e08fc9d5`; RecordStore does not require Core. No downloads, replacement Core, full worker/server or GUI run.

- Nine scoped stock tests passed per tree (36 total) covering retries, cold read, invalid revision, pending vs absence, lease and quiescent fences, canonical genesis, pinned prefix and reopening.
- Four separately built, test-only witness runs exercised actual SQLite databases. Each compared eight deterministic binding sets across attempt and canonical storage, including zero and near-integer-limit revisions and coincident non-nil identity fields. Per tree: all 16 SQL headers, 32 stored BLOBs and 24 receipt digests matched independently computed expectations using Python hashlib. All 32 nil-ID preflight rejections left the fresh root empty. All 64 mismatched-ID reads returned the expected rejection (four positions × eight cases × two database modes).
- All four complete traces are byte-identical: SHA-256 `e2f78dc329a312c420d058bdebce2172c3bd14cff2e2cdf3b0f38b31ee5cb9c1`. The overlay is not part of the patch.
