# Git extension: borrow paths in the history cache

Extensions base: `0e23516704766f4eeed6b881172f91ef7ebafec7`.

Before: reading a historical diff built and dropped an owned path inside the
lookup key. Now the cache compares the stored path against the caller's
`&str`. Insertion still owns its key; alias recognition, replacement,
LRU promotion, byte limits, value identity and SDK protocol do not change.

Verify: `cargo test --locked -p extension-git`. Package each version with
`python package.py --package git --output DIR`, using distinct Cargo targets,
unpack each ZIP into a separate `git/` under a wire fixture directory, and
run `python tests/wire.py --packages DIR --wire` on both. The two native
executables were distinct and all 73 fixture frames matched.

Optional allocation check: append `verify-lookup.rs` to
`packages/git/src/cache.rs` in disposable copies of both checkouts, then run
`cargo test --locked -p extension-git --bin git
cache::history_lookup_fixture::measure_history_lookup -- --exact --nocapture`.
This allocator is for the test binary only. Fixture counts do not imply an
application memory or latency measurement.
