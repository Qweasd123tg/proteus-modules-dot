# Storage: one selection state for validated SQLite terminal reads (#0996)

Previously the private scan tracked both a provisional result and whether it had consumed a one-shot callback. Both represented the same fact. Keep the result as the single indicator and require a reusable projector on the three private helpers. All production callers already satisfy that bound. The explicit duplicate check still runs **before** projection, so a selected key is projected at most once, even when the projected value itself is `None`. Matching does not terminate the scan. A malformed suffix or inconsistent final head still invalidates the provisional result.

Product Rust +4/−10 (net −6 lines; −202 bytes). No shipped tests changed. Public signatures, selected status/body semantics, query text, journal fields and digests, transaction and lease boundaries are unchanged. No application RAM or speed claim.

## Apply and reverse

- Modules `22c3e08835d834ea2f7899c3148742c85d2ef693`: tree `d2163abaecdc406241c59907b3ef2ddb6b9492d2` → `e556f262ff4cda904671393011b3ffb3f99067be` → exact input.
- The same patch also applies atop Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` and 92 selected Storage/context patches through #0990: `2fc6d110b8f174b4a60b0972c3da051df626435d` → `c3b318ca2a4cfcf53faf0d4b35d42f4b16e2dd1d` → exact prior stack. The 92 inputs match blob IDs at Dot `85b21f10e605575f9978474993833a3f677f1541`. The stack reverses to stock tree `ad0bb0adfe25818db4d2ce3a698869889de3d700`; do not apply that stack to current main.

A repeated application is rejected on both bases and leaves the trees unchanged. Patch SHA-256 `ef26e93ef696850ad926fe5a434fabc5e5a3e03162deb0a8f1db5bc5725ea8cc`.

## Native verification

Rust 1.100.1, 25 existing RecordStore tests on each of the four trees, 100 passes total. Five metadata configurations per tree (default, sealed-only, SQLite+object, object-only, SQLite-only); both candidates built with warnings denied. The isolated lock uses 92 registry entries from the respective Modules locks. Direct compilation uses matching cached dependency artifacts with workspace features, including bundled libsqlite3-sys 0.39.1 and the exact allocator-api2. All 15 RecordStore files match Git objects before and after witness restoration. No full worker/Core, GUI, HTTP, or package run.

A separate, temporary native test covers 954 observations per tree in SQLite in-memory transactions: 84 misses, 51 receipts, 51 deliberately empty projections and 768 expected errors. In 420 cases a record was projected before the scan failed. The stress fixture omits the unique-key constraint only to exercise the private duplicate guard in isolation, not to simulate production schema admission. Twelve selected duplicates are refused before a second callback. Invalid keys, short rows, broken digests, missing or surplus rows, revision breaks and stale heads remain errors. Python independently checks the selection, callback position, receipt SHA-256 and exact diagnostics. All four traces match byte-for-byte: SHA-256 `d122e4c94be16ffe92a2284f7a02c793be92441cf62b3b96e8cb7283819f26f5`.
