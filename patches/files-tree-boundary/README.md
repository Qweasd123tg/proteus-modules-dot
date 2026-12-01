# Files: one listing adapter and one tree presentation

Before, the Files panel, individual folder expansion, and expand-all independently constructed the same session-scoped request and decoded it as a listing. Both preview and panel separately built the same row projection and tree options.

Now Files owns the single listing adapter at the SDK boundary and the single tree presentation. The pure Project tree still takes an injected loader and owns caching, expansion limits, and traversal. Preview still uses its inert local fixture instead of the server. The endpoint, session scope, fallback, and public widget and wire contracts are unchanged.

Base: Proteus-harness/Proteus-desktop-extensions at `0e23516704766f4eeed6b881172f91ef7ebafec7`.

Verification: `cargo test --locked -p extension-files` (47 tests); packaged old/new worker through the upstream wire fixture (22 matching decoded frames including preview and compatibility paths); separate exact decoded parity for expand-all with two cold descendant folder reads. No startup or memory benchmark.

Re-run the focused comparison with `python3 check-expand-all.py EXTENSIONS_CHECKOUT BEFORE/files AFTER/files`, where both arguments point at unpacked ready packages.
