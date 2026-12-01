# Markdown: borrow language names while rendering

Extensions base `0e23516704766f4eeed6b881172f91ef7ebafec7`.

Host content already owns renderer names. The synchronous Markdown parser
can borrow those names instead of allocating a temporary String for each
name. The Document still owns its independent retained cache key and copies
names only when policy changes. Preserve string filtering, order/duplicates,
math alias priority, quote/example fence handling and exact cache invalidation.

Apply with `git apply --check extensions.patch && git apply extensions.patch`.
`cargo test --locked -p extension-markdown-render`: 54 unit and 3 boundary tests.
Build before and after with `python package.py --package markdown-render --output DIR`.
Extract each ZIP preserving executable modes, then run
`python verify-languages.py OLD_PACKAGE NEW_PACKAGE` for six byte-identical
wire updates. Routine packaged fixture matched two decoded frames.
Separate SHA-identified binaries. No app performance claim.
