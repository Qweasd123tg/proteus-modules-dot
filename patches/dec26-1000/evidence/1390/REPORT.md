# Graph history: page-local author identity ownership V3

Base Extensions main `3c7dc2ac7e807c42d93db4c94d3239df0113e9bb`, AGENTS inspected. Applied atop cumulative accepted Git graph narrowing and #1363 History age proof (source blob gate in blob-hashes.txt). No public widget, wire, SDK, pins, IPC, import/export, or worker changes. Exact three source files listed in blob-hashes.txt. Patch-id d182d29c304441e9aaf52bbac450974584bd0aff; SHA256 6818544c6e03990563e3ecc0ed19ccfee1371622446a0db1cecca98ba1074b90. Forward and reverse apply --check both passed against exact cumulative copies.

## Cause and mechanism
History's actual PAGE is 100 rows. Every decoded graph commit retains two independently allocated strings (author name, email) and derives GitHub avatar identity even when repeated. Branch history drops email, retains author and derives avatar from raw email. V3 stores the same author/email pair in one owned string plus exact UTF-8 boundary; only repeated exact pair inside one page promotes the first row's string into shared Rc<str>. Two borrowed raw (author,email) keys refer only to already appended rows within decode_page (no permanent index, cross-page map, self-reference, hash, or mutation-dependent graph index). Unique records remain owned, empty identities allocate nothing; branch path remains one owned name and raw email avatar derivation. Row type remains 144 bytes. Shared identities require one temporary promotion allocation per page, not permanent extra index. Graph search/render accessor consumers switched to preserve exact author/email bytes and avatar. All allocations safely scoped to ordinary Rust ownership.

V1 was rejected: branch unique retained about +408 KiB in 50k rows. V2 was rejected for ordinary mixed/eight CPU controls (+3.86–5.01% paired); V3 avoids Rc promotion for unique identities. No rejected variant counted.

## Exact source experiment
Rust 1.100.1 release -O independent source extraction of old and candidate history_data.rs with actual pinned SDK and graph/inline_list source, same preconstructed JSON page on both routes. Actual decode_page measured, not a made-up identity loop. 100 entries per page, 4,000 decodes per process. 7 randomized A/A+B triples per case, CPU3 process user+system CPU, medians; paired ratios vs A1. Pss_Anon median fresh-process /proc/self/smaps_rollup after decoding 500 actual-sized pages, accumulating 50,000 records, dropping each temporary page; 5 paired runs, no whole app/loaded-history/wire/render claim. Relative differences are synthetic conditional outcomes, not traffic statistics.

| Workload | A µs/page | B µs/page | A/B paired change | A/A paired change | Wins |
|---|---:|---:|---:|---:|---:|
| graph same | 83.393 | 66.702 | −19.60% | +2.61% | 6/7 |
| graph alternating | 81.802 | 72.512 | −16.42% | +10.55% | 7/7 |
| graph runs20 | 101.979 | 94.511 | −13.22% | −8.22% | 5/7 |
| graph unique | 121.419 | 109.452 | −8.93% | +1.40% | 4/7 |
| graph eight | 91.774 | 88.181 | −0.75% | +1.01% | 4/7 |
| graph mixed | 89.458 | 85.468 | −3.47% | +1.75% | 6/7 |
| graph empty | 74.322 | 69.373 | −0.46% | −1.46% | 4/7 |
| branch same | 125.347 | 120.982 | +4.47% | −17.22% | 3/7 |
| branch unique | 98.767 | 87.074 | −5.44% | +7.75% | 4/7 |
| branch empty | 78.566 | 70.869 | −3.59% | +3.15% | 4/7 |

Branch same control is inconclusive (absolute B lower, paired median +4.47%, 3/7, A/A −17.22%); no stable regression shown. Unique timing also noisy. No global CPU claim.

| Retained 50k rows | Before KiB | After KiB | Delta KiB |
|---|---:|---:|---:|
| same graph | 21084 | 16444 | −4640 |
| alternating graph | 21080 | 16492 | −4588 |
| unique graph | 21420 | 19940 | −1480 |
| unique branch | 16420 | 16420 | 0 |
| empty branch | 14060 | 14056 | −4 |

Native field parity: 18 groups x300 rows=5,400 field-equivalence cases for hash/short/summary/author/email/avatar/time/parents including exact UTF8 boundary collisions, missing/malformed data, valid public numeric avatar, empty/repeated/unique/mixed identities. New test asserts exact Rc ownership distinction and original branch avatar behavior. Source fixture includes no graph frame/layout timings and makes no whole-app FPS or PSS promise. Risk: accessor enum dispatch and UTF8 boundary slicing could add tiny graph-render/search CPU; native widget/search semantics covered, actual device interaction still required. User should decide whether this modest multi-MiB conditional reduction justifies ~100 production lines of encapsulated ownership instead of a trivial micro-change.

Raw cpu.log, memory.log, parity.log, fixture sources and A/A+B runner retained in evidence. Native full direct test links existing pinned rlibs (native-deps.txt) rather than rebuilding workspace; exact test status in native-tests.log.
