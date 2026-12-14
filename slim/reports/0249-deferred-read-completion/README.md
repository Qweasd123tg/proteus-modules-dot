# 0249: Make deferred HTTP completion one result

Base Extensions `2664fbd16f94a5598762f21eda6d19690dc65659`. [Patch](../../ready/0249-extensions-return-deferred-read-completions-together.patch). Product +25/−26 (−1); tests +22/−12. Deletes one persistent flag and the separate drain call.

Return one optional completion from `Reads::tick`: ready views and whether to poll without a view. Preserve no event versus an event whose only view closed, retry and request order, invalidation and TTL. Independent of #0219 and #0247, with both application orders and reversals checked.

Exact source proofs: 12 hunks across two files. Native Rust 1.95.0, four combinations: 112 SDK tests per combination without HTTP and 125 with the HTTP feature, excluding five socket tests. With real Host dispatch and synthetic channels, 240 cases/1,200 steps matched exactly (459,816 output bytes). Covered empty addressed completions, retry, close/rebind, stale session, failure/disconnection and limits. No Cargo-wide, server, or GUI run; no performance claim.
