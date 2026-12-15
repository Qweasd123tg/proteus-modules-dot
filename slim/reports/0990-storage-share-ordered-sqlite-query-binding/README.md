# Storage: one binding path per ordered SQLite scan (#0990)

The physical SQLite prefix scan selected its statement and positional parameter shape separately; each paged read also branched twice on whether it was the first page. A single bound/no-bound decision now drives each path. Bind the resulting zero/one/two ordered integers through rusqlite's borrowed statement rather than constructing two query branches. Statement text, physical rows/columns, validation and transaction boundaries are retained. Prepare still comes before numeric conversions, page length before resume position, and mismatch/I/O/error order before returning an outcome. No new public item, no removed fixture or store protocol, and no change to reads outside these scans, write ordering, recovery checks or on-disk formats.

Product Rust +13/−18 (net −5 lines; −33 bytes); no shipped tests changed. This is simplification, not a measured latency or memory improvement.

## Apply and reverse

- The same `current.patch` applies on Modules `22c3e08835d834ea2f7899c3148742c85d2ef693`, tree `d2163abaecdc406241c59907b3ef2ddb6b9492d2` → `c0a28d1d29745f9378d5a7fcf9dc21b256a18f2f` → exact input.
- It also applies atop Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` and 91 selected Storage/context patches through #0984, tree `beb176a4f2635ee10b0c16413adc9c9313881443` → `2fc6d110b8f174b4a60b0972c3da051df626435d` → exact prior stack. All 91 linked patches are matched by blob ID against Dot `921ddac5efa8f5536891d7fa14af05430c907d1a`. The stack reverses to stock `ad0bb0adfe25818db4d2ce3a698869889de3d700`; do not reapply that stack to current main.

A second application is rejected on both bases without changing either tree. Patch SHA-256 `703cb95fec5b18c51b55f2bb80ec2fbe98132d1ceb332bab0f3fd61880aa8340`.

## Native verification

Rust 1.100.1: **25 existing tests per exact tree**, 100 total, none ignored or filtered. Five metadata configurations (default, sealed-only, SQLite+object, object-only, SQLite-only) on all four trees. Final candidates also built with warnings denied. All 15 RecordStore files matched the actual Git objects before and after the test-only witness. The isolated lock retains 92 registry entries from both real Modules lockfiles; direct compiler links use the matching cached artifacts (a workspace feature superset with bundled libsqlite3-sys 0.39.1 and exact allocator-api2). No alternate Core; the actual Modules pin is `83040d80a2ed41ba2eca5ea80f5acbc2e08fc9d5`. No full worker, Core, GUI, or HTTP build claim.

A separate native witness on actual SQLite databases checked both physical projections and independent ordered row expectations, including exact selected columns and payload bytes. For each of the four versions it checked 84 prefix observations, 42 page operations (empty requests, first/resumed pages, and saturating large limits), six snapshots pinned before a concurrent connection's WAL commit and six fresh views after it. It also checked four missing-table preparations before conversion, six typed integer overflows in the bounded projection (unbounded needs no conversion), six autocommit refusals, six typed callback/column errors stopping at the same second row, and the pager's unchanged incomplete/visitor-error behavior. Every trace is byte-for-byte identical, independently verified by Python. Trace SHA-256 `9b8dec9dce60b4aba8b01000180ffd80cec772d6f152f1b85981a387c62bcaf7`. The witness is not shipped.
