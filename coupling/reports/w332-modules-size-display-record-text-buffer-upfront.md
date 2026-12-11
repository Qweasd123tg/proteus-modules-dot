# W332 / Storage: size one staged display line from the stage itself

Modules `f01caab3a939fe7ba415e4a6e95f6d6478331cdb`; Dot inventory `587f14a8035fe756d3226b20982ddf473523b940`. Standalone, no prerequisites. Also tested over #1345, #1374, #1413, #1415, #1419, #1486, #1547 and #1551. SHA-256 `763a3e73bde75e7ad58f2c4bfa78e377394125431e400add97778f3de4ab9f6c`.

**Why.** Display rows are staged in increasing positive sequence order. A stage whose last visible sequence is 1 contains a single record. When that record crosses the reader buffer but fits the normal page budget, the private stage has already counted every byte including the newline. Give the existing scratch vector this exact capacity hint instead of doubling it several times. No new index, I/O, threshold, contract or dependency. Allocation failure keeps the original read path. Complete buffered rows, oversized rows, multi-row stages and ordinary canonical paging keep their existing handling. Delimiter, decode, prefix, identity, source version, cancellation and lock checks stay in place. No change to the number of messages stored or returned.

**Native scoped A/B.** Direct Rust 1.95.0 storage leaf test binaries, existing pinned dependencies, opt-level=0, private-conversation feature. Synthetic Unicode text, one Append unless noted. Created real sessions, then released the writer, restarted the storage service and opened a fresh display snapshot. Measured additional live Rust allocation high-water strictly around `StorageService::execute(ReadDisplayRecords)` with limit 64. Both JSONL and SQLite agreed on both bases.

| Input | Temporary line capacity B | Additional peak B |
| --- | ---: | ---: |
| 500 short messages | 262,144 → 160,792 | 679,174 → 577,822 |
| 5,000 short messages | 2,097,152 → 1,609,292 | 6,664,722 → 6,176,862 |
| 500 longer messages | 2,097,152 → 1,644,792 | 4,004,136 → 3,551,776 |
| One small buffered message | 0 → 0 | 2,909 → 2,909 |
| 5 × 1,000 messages | unchanged | 4,630,238 → 4,630,238 |

The returned allocation stayed the same. This helps a single staged bulk row, not incremental appends generally; no claim about end-to-end startup, whole-tree PSS, resident capacity after the call, or timing.

**Checks.** Compared serialized display responses with canonical reads of each exact snapshot, including a rewind. Checked empty terminal page, invalid cursor/limit, mismatched identity, cancellation at capture and expiry after release. Additional stock-source probe: 10 exact sizes around 8 KiB, 16 KiB and 4 MiB including the newline. Checked projection refusal at the existing page limit, unmodified round trips, missing-delimiter failure and retry. Both before and after: 26/26 tests on clean source (24 existing plus 2 probes) and 26/26 on the stack (25 existing plus the route probe). Forward/reverse apply, whitespace and rustfmt checked. Local evidence: run.py, case.rs, boundaries.rs, tests.log, stock.log. No GUI, Core or portable rebuild.
