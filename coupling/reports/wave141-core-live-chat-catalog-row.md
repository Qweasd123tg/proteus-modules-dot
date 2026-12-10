# Core: build live-only session list rows from their existing store

Base: `Proteus-harness/Proteus-core@7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Dot dedup: `architecture/reduce-coupling@b0219cf73592dc5051aad9453a52bb4c826ab4dd`. The earlier descriptor-timestamp (#0180) and resident-preview (#0283) changes are already in the upstream source and are preserved. This targets ordinary `/sessions` and workspace-scoped `/sessions/current`; no change to key handling, storage formats, access or filtering.

**Change.** The fallback for a live session that has no matching stored row already needs a session store. Previously it asked the runtime for an owned directory before checking for a fresh empty draft, then copied that directory into the output row and queried the same runtime for its store again. Pass the borrowed store to the private assembler instead. Only a successfully emitted row copies its directory, directly from that store. The workspace still comes from the running server. Timestamp and parent still come from the descriptor. The store is an immutable member of the runtime, which the roster already holds; no new lock or ownership lifetime is introduced. The scoped/durable roster merge, activity, count/preview calculation, transcript-error propagation and ordering are unchanged.

**Native production checks.** Official Rust 1.95.0, `cargo test --frozen -j1 -p proteus-core --lib --no-run`, using the shared dependency cache. Built stock, tested it, then applied the patch to the same exact source tree and rebuilt Core; Cargo reported a non-fresh Core test artifact in both. Before and after, ran the following exact `app_server::http::tests::sessions::` cases, serially, with the local session-storage and reference module binaries:

- `route_new_session_registers_an_independently_addressable_session`
- `session_summaries_join_durable_activity_and_scope_drafts`
- `sessions_route_lists_uncached_and_stale_candidates_without_replay`
- `route_new_session_keeps_background_turn_registered`
- `route_resume_reuses_live_session_without_persisted_directory`

Result: **5/5 before, 5/5 after**. The existing mixed-roster case now also checks the live-only row's session directory, running workspace, parent ID and descriptor timestamp against the owning handle/store. It continues to cover cold and live persisted rows, an unmaterialized draft with resident text, a foreign workspace, activity and preview.

**Isolated copy evidence (not process RAM or elapsed time).** `python3 verify-projection.py <stock-checkout> <patched-checkout>`, with Rust 1.95.0 on PATH. Extracts the exact production fallback, private row assembler, runtime store/directory and handle directory methods; uses fixture implementations of summaries, event/activity reads and output type. No storage I/O or model. A counting allocator tracks allocations whose requested size equals the 257-byte fixture directory while projecting one row. Counts, with complete fixture row/error equality:

| Case | Before | After |
|---|---:|---:|
| Fresh empty draft, hidden | 1 | 0 |
| Fresh with resident text, display-only | 2 | 1 |
| Fresh with resident text, transcript summary | 2 | 1 |
| Transcript-summary read returns error | 1 | 0 |
| No session store, hidden | 0 | 0 |
| Existing non-fresh session with no resident rows, display-only | 2 | 1 |
| Same non-fresh session, transcript summary | 2 | 1 |

All seven A/B outcomes repeated twice. The directory is a synthetic Path, not a measurement of filesystem I/O. No full workspace, GUI, provider, or PSS benchmark. The durable catalog fast path is unchanged; no claimed improvement there.

`ready.patch` SHA-256: `13d547299faa1a255a8c89300468bc31fe34daca4a4bb9bd870ba44ec5c4fd55`.
`verify-projection.py` SHA-256: `f5039dcd2d22d297a10a88aed1812368e90f9deada5a30c88acb8f09e267a3ac`.
