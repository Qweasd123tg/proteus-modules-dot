# rg-search: render matches in the final text buffer

Modules base `0debbc8c8fdaee35da3306ce23794675bbb316d5`.

The search tool's output formatter previously allocated a path string and a
complete row for each match, built a vector, then joined and copied its rows.
Write path/source, optional line and trimmed content directly to the final
buffer. The context provider still returns its original chunks; no change to
ripgrep, path filters, cancellation, limits, metadata, or protocol.

Apply with `git apply --check modules.patch && git apply modules.patch`.
`cargo test --locked -p rg-search` with the Modules-pinned Core checkout in
`PROTEUS_TEST_HARNESS_ROOT`: 13 passed, 1 ignored. The native formatter fixture
covers missing path and nonnumeric line. Build both sides with
`python package.py --profile dev --package rg-search --output DIR`, extract,
and run `python verify-rg-text.py OLD_WORKER NEW_WORKER` for six exact JSON-RPC
frames with Unicode matches, two-line order, no hits and provider parity.
No wall-clock or RSS measurement.
