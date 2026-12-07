# P5 / PR12: settlement deadline cancels an external Node hook

Test-only extension of the previous public Hook/v8 witness. The Node handler waits on its real AbortSignal. The export's own timeout is longer than the enclosing cleanup deadline, so the timeout journal witness can only come from the existing settlement budget. A marker confirms the worker saw cancellation; the next observer is skipped for this turn. The next turn runs both observers and persists through the same storage writer lease. Exact settlement ACKs for both turns come from the normal JSONL SDK worker; the old journal prefix stays intact and a cold read confirms the result. No permission, wire, or production changes.

[Native result](native.log): **11/11** hook runtime tests, including the new real-process deadline witness. Rust 1.95 and Node version, actual reference/storage fixture hashes, and exact tree in [inputs](inputs.json). Patch SHA-256 `12da61400f7e4bcd0148b536551789d34530925815e2a460536a0b2dabb5ea16`. Matches existing hook-order test as base, not intended to be applied out of order.

Run from Core checkout with Node, the native fixture binaries and existing `PROTEUS_TEST_REFERENCE_MODULE` / `PROTEUS_TEST_SESSION_STORAGE_MODULE` bindings:

```sh
cargo test --offline --locked --jobs 1 -p proteus-core --test hook_runtime -- --test-threads=1
```

This is cooperative cancellation inside existing v8 and one storage path, not independent background ownership or acceptance of all extension points.
