# OpenCode Go: project the refreshed public catalog after retiring the old rows

Proteus Modules `f01caab3a939fe7ba415e4a6e95f6d6478331cdb`, Dot parent `1b55af045447fcaa681dba0db5c643f6713ad68a`. The production patch is restricted to two private native Go catalog files. Applies with strict whitespace checks to exact source and after #1376 (shared HTTP client).

A due successful catalog request previously kept the previous generation, fetched body, freshly parsed generation and its independent public copy alive together. Keep one strong reference to the immutable public part of the new generation, publish as before, await the same optional disk write, then materialize the owned result. If another lookup installed yet another generation during the save, return the one actually fetched, not the later one. No write lock is held during copying or disk I/O. Ordinary warm reads retain their previous locking and cloning; failed refresh, source, size limit, validation, ordering, snapshot publication, 300s/15s deadlines, auth and quota are unchanged. One small Arc allocation per resident generation is the tradeoff; not a reduction in idle memory or necessarily total bytes allocated.

**Measurements.** Native staged Go catalog code, inert single-use byte source at the HTTP-byte boundary. No sockets, providers or real credentials. Process-wide tracking of requested, simultaneously live Rust heap bytes; median of three independent runs per combination, above the start of the catalog call with the old cache, fixture bytes and test expectations already allocated. Not RSS/PSS; neither network-body collection nor Desktop were measured. For successful refresh with a writable on-disk snapshot:

| Input | Additional peak before | After |
| --- | ---: | ---: |
| Shipped 26,737-byte seed (32 chat rows) | 22,360 B | 12,976 B |
| 32 fixture rows, 80-byte descriptions | 15,320 B | 8,940 B |
| 1,024 rows, 500-byte descriptions | 1,355,432 B | 717,684 B |
| One deliberately large 1,000,000-byte description | 2,000,316 B | 1,000,626 B |

The realistic packaged seed saves **9,384 bytes during refresh**, not hundreds of MiB. Large synthetic cases establish scaling only. The same peaks held with no disk destination and with an injected later publication. Invalid refresh followed the previous fallback (seed additional peak 10,279 B in both). Catalog rows, failed-fetch backoff and hot-hit behavior matched, including one fetch only. In the forced interleaving, the first caller got its fetched generation; its following warm request saw the later generation. This is a deterministic scheduling seam, not a multi-thread race stress test.

**Verification:** 4 inputs × 4 modes (disk, no disk, interleaved replacement, invalid) × 3 independent executions × 3 variants (stock, patched, #1376+patch) = 144 native synthetic trials. Four checked-in offline Go tests passed on each variant (12 total invocations). The exact pinned model-pack code was compiled with existing dependencies and a scoped test harness; full Cargo, Portable, live API and whole-application runs not performed.
