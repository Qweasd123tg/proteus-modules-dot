# Git: keep an already-hot cache record in place on redraw

Extensions base `ae71d632df28529516de7e886ac72f80bac494a1`, Dot checked through `01e977a44a169450fa379f3ba972f4fa5b3d1f85`.

Repeat reads of the displayed working diff, commit, or commit diff previously checked the cache from oldest to newest, then removed and re-appended even the last (already hot) entry. Check that entry first; only a non-last hit needs promotion. Both production callers have unique keys: working insertion removes the previous path; history insertion removes overlapping aliases within a kind (including the diff path). Other hits still promote in the same order. Existing 16-record/8 MiB limits, eviction, HTTP freshness, UI schema and document actions are unchanged.

- Rust 1.95.0, pinned SDK, full existing Git package suite: **81/81 before and 81/81 after**. Exact production Git binaries also passed the stock Git protocol-4 loopback fixture: **163 messages checked in each run**, synthetic backend; no real repository or Git command.
- Deterministic native cache A/B: 512 traces × 48 operations = **24,576** steps over inserts, reads, colliding short aliases, worktree removals, shared history kinds, count/byte evictions. Returns, cached payloads, aliases, eviction order and retained byte counts after every step produced byte-identical 6,521,561-byte ledgers (SHA-256 `9e57ed259b8fd3ddadca43434af4c2eeb6a9ec23b353f6da01425dd6f449bba1`).
- With 16 records, 1,000 consecutive reads of the most recent one required **16,000 → 1,000 predicate calls**. A miss stayed 16; on an older hit the additional newest check costs one comparison (oldest 1 → 2). This is a local hot-path tradeoff, not an FPS or memory measurement.
- Patch passes forward and reverse checks with whitespace errors denied. No full GUI/Portable build, writes to upstream, or product-speed claim.
