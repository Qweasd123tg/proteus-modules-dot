# Use the live lookup's session key for activity publication

Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`; Dot dedup `9a08117da918a3994897bcf5050d367da42c39fa`. Scope: the read-side active-session registry lookup and explicit SSE session-activity publication. No changes to which sessions are registered, which callers may look them up, endpoint admission, roles, session opening, permissions, shutdown or persistence.

The explicit activity emitter used to resolve the input path to a session key, look up the handle, then resolve the input path a second time just to label the event. The emitter now keeps the lookup key and moves it into the event. The registry mutex is released before activity is read or sent. Ordinary registry-only lookups use the existing borrowed-or-owned key helper directly instead of allocating a temporary copy of their argument. Successful canonicalization and fallback-to-original spelling on errors still come from the same helper. The separate long-running watcher already publishes with its registered key; this patch concerns explicit notifications, including SSE setup and queued-message updates.

## Verification

Targeted builds `cargo +1.95.0 test --frozen -j1 -p proteus-core --lib --no-run`; local reference and session-storage fixtures. The new native test compares real event bytes for the registered ordinary path and the same path ending in `/.`; an unrelated path has no event. Other selected stock tests cover shared SSE encoding, stream retirement, storage summary notification, session route addressing and path identity. No GUI, WAN, whole-app RAM/frequency/latency or full-suite claim.

`python3 verify-key.py CORE_GIT ready.patch CARGO_COMPILER_ARTIFACTS_JSONL RUSTC` runs a separate native differential. It extracts both actual lookup/emitter bodies and Core's actual ancestor resolution on a real temporary filesystem. A fixed in-memory roster replaces Tokio contention; a recording sink replaces activity sampling/wire encoding. Counters cover calls to the key helper, calls to Rust's `std::fs::canonicalize` (not kernel syscalls), and allocator requests made by the measured method. The returned session and emitted (session, path) pair are compared against independent expected values. No mutation/concurrency or permissions tests are performed in this witness.

| Publication input | Key resolutions before → after | std::fs::canonicalize calls | Alloc/realloc calls |
|---|---:|---:|---:|
| Existing registered directory | 2 → 1 | 2 → 1 | 12 → 5 |
| Same directory with trailing `/.` | 2 → 1 | 2 → 1 | 12 → 5 |
| Registered draft below three missing components | 2 → 1 | 8 → 4 | 14 → 6 |
| Unregistered ordinary path | 1 → 1 | 2 → 2 | 7 → 6 |

The draft was not materialized. For lookup without publication, canonicalization counts were unchanged; allocator requests dropped by one in all four fixtures. The number of ancestor probes depends on the filesystem. These are operation counts for this isolated method, not whole-application resource measurements.

Exact native results: **7/7 before, 8/8 after** (SSE plus the three addressing/path cases above). All four stable-path lookup and publish differentials agreed on both runs. Patch SHA-256 `abb7cbe4ba04ebfa4018408f6046c2794eee739efa14fd80cb031292b893e0ab`; optional checker `70c68b3cc06f9424d922f02c190e36ad2a64676630bc458adf14e125808bbb94`.
