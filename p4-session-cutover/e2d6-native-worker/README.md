# P4 / E2d6: Read the persisted first append in a real storage worker

A dedicated private single-method worker now reads the same exact V2
expectation and recorded terminal on disk. A request contains only the
original saved basename and full UUID; it does not supply a terminal,
receipt, transcript, filesystem coordinates, or write permission. The
response is bounded and contains the checked receipt, original cutoff
and binding, and reconstructed state from the same guarded read. The
worker exposes this method only in the existing private-feature process
entry, with a separately selected mode. The ordinary worker dispatch,
old private methods and SDK source are unchanged. The hidden Rust
Contracts surface gains a type and method; no ordinary protocol capability
is added.

The real non-test worker was built and launched against one disposable,
actually migrated fixture for each of JSONL and SQLite. Both used an
independently fingerprinted loaded synthetic profile before migration.
In four fresh child invocations (two per backend), the complete typed
reply matched the independent expected state and receipt. The journal,
Control, receiver database and sibling stayed byte- and inode-identical;
one existing lock PID was updated per backend. The external controller
sent no expected terminal or prepared state to the worker. The exact
build and verification pins are in native-proof.json.

Apply 0001 to Core E2c1 tree
`89423f2d1dadbd37396c19bca39417d8cf4d9f31`; it yields
`983527fd39e047b9a540457f2b38ad495c39707e`. For the worker, Modules
0002–0003 apply on E2d5 production
`0f380074e91871cfb6051d223c6e54e86a482967` and yield
`9278ffe84de9387a8a27a982640af01d266e8516`. Build with the Unix
`private-owner-resolution` feature against the matching Core contracts,
protocol and SDK sources. Optional test-only 0004 applied directly to
that worker tree yields `1e501335ad9813ece08c288d7e8b64e24b8e06ba`;
it includes the preceding E2d5 witness, so don't apply it separately.
The supplied controller expects the earlier exact fixture helpers and
Core fingerprint-only binary by SHA, plus the exact producer and worker.

This is a process-level storage test. The old Core fingerprint helper
loaded the synthetic profile, but did not act as caller or startup
router. Core→worker, ordinary startup, HTTP/CLI/Desktop and writable
continuation after normal reopen are not verified here.
