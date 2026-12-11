# Core: release each owned cache page row when its JSON representation is ready

Core base: `1f2dd17e279212ecd23acd61732758c390b496b8`; Dot reference: `510a3df5496ecc8bcdea71b59b39e8fd763f3942`. Independent; no prerequisite. Patch SHA-256: `e1ed117f3f9b6bcb583b598424e08ec670c774cea7cf9ac7811cfa2f8c4bcffe`. Applied via git to the touched file exported at the exact Core commit, verified identical to the tested edited file. No upstream edit. No changes to journal, protocol, identity, authorization, redaction, checksums or cache validation.

**Where it happens.** The 50,000-message synthetic resume fixture records one history mutation. The headless launcher starts server HTTP with `--resume-session`; readiness is sampled through `GET /events`, not by issuing `GET /history`. Explicit cold resume on a cache miss opens a validated view. In `project_startup_view` canonical and display data are projected, prefix fingerprints computed, and the most recent page exposed. On admission to large-history publication the function schedules a blocking `projection.save` and returns the page without awaiting that save. The writer must still produce/source-check the full cache (canonical conversation, display pages, prefixes, completion reference). Both startup history variants feed an **owned** row iterator into `write_transcript_iter`. This is a concrete reason Core can continue doing work after the first SSE page. It does not establish which phase consumed most CPU or generated the synchronized PSS maximum. The separate stale-cache background refresh is not the path on a cache miss.

**Change.** Previously the worker converted a borrowed slice to a JSON array but retained every original row until after hashing the complete array and handing it to the pack/storage writer. It now drains the same page's reusable vector, converts one row at a time, and drops that row. Array capacity is reserved once. Borrowed-row paths do not release the backing caller's data and should not be credited with the same savings. Row count/size budgets (50 rows, normally 4 MiB), segmentation, custom row serialization and storage order are untouched. An oversized single row still transiently needs both representations.

**Verification.** Focused native Rust harness uses both exact `write_pages` bodies; only host store, hash and packing are substituted. Parity tests compare complete compact JSON bytes per page, row/encoded-byte lengths, section counts, pending-pack decision and queued-store rejects, plus row-size splits above 4 MiB and a serialization error. Matrix: 9 input lengths × 5 widths × 4 pack cutoffs × success/failure = 360 cases per serde mode plus explicit boundaries/error. Default serde_json and preserve_order variants tested. Real filesystem/storage engine, HTTP and whole-product binaries were not rebuilt for this patch.

**Allocated bytes in only the writer**, above its pre-call baseline, with owned synthetic strings and a counting allocator; hash/pack worker substituted rather than reporting this as process PSS:

| page | live at pack handoff: old → new | max during writer: old → new |
|---|---:|---:|
| 50 × 96 B | 12,576 → 7,776 | 12,576 → 7,776 |
| 50 × 64 KiB | 6,556,576 → 3,279,776 | 6,556,576 → 3,345,136 |
| 1 × 4 MiB | 8,390,016 → 4,195,712 | 8,390,016 → 8,389,840 |

No multiplying a per-page saving by 1,000: those pages are written sequentially. On short messages this cannot by itself explain a hundreds-of-MiB peak. Next evidence needed for the global question: correlate allocation/PSS sampling with end of strict storage validation, real projection/cache page write+HEAD commit, and allocator trim. Compare same seed/cache settings and same observer lifetime. The target here is less overlap on the writer, not a second readiness criterion.
