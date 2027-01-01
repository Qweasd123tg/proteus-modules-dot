# TUI Mermaid: source-frame title geometry, isolated candidate V1

Status: isolated GO under the frozen acceptance gate, full native solver/render HOLD. Safe Rust, no new global cache or protocol change. Standalone candidate, not a combined application speedup, not an accepted numbered patch.

## Source and scope

TUI base `27ce6da4fce8441bf6b4a56fea8926b9773da2f7`, AGENTS blob `e70a46b3e8907b472a6594868efb447192146d12`, changed path `packages/cli-rs/crates/mermaid/src/flowchart/routing.rs`, original blob `53b40185aa294439cb144787f781fd83769e3791`. Exact standalone two hunks (1009 bytes, SHA-256 `0a1e4bfc762a4cd12d87ba59b7ba81ab48501f44dc3f86aefbc9f6a05293b1b0`); exact cumulative variant (1009 bytes, SHA-256 `705a45b0f3027d4528df660d180a6aa4c68258135037ecd06272a26a6cc3ec84`). Strict forward/reverse source comparison passed. Exact standalone strict forward/reverse and cumulative refreshed offsets after #3265 count + #3270 route-edge owner + #3271 label point + #3274 lazy buses, strict source exact reverse. #3267 text and #3269 outer layout disjoint, #3272 sweep report-only HOLD not prerequisite. Do not add phase gains or claim combined native result.

The actual immutable source frame is picked once per obstacle search, with node precedence when IDs coincide. Every eligible candidate formerly re-ran the same title line parsing, padding, width and rectangle computation. Keep the original guards (frame, first point, raw empty label), original connector and title containment order; lazily memoize just the six-integer Bounds in a local std::cell::OnceCell. One fresh cell per search, no heap-held text, no global state, no change to other title checks or routing geometry. source_frame `Option<&SubgraphBounds>` fixed per avoid_node_obstacles and immutable source frame label/bounds/side/map. `intersects_source_title` predicate closure can execute many times from `intersects_structural` after node check; same candidate point and connector, only title rectangle constant. `title_bounds` routing.rs68–83 constructs lines via actual split_lines(&frame.label), height, label side top/bottom, left=frame.left+2, width max exact width(format!(" {line} ")), center fields zero. Called by source predicate886 and elsewhere (clear_title_port99 and structural frame loop894) unchanged. `contains` routing.rs85–91 pure integer bounds; source_connector788–800 pure source geometry using side_for_outside_point and bounds_border_point. Inputs immutable within one search; if no frame, candidate no points, raw label empty, earlier intersects_node short circuit, title computation never occurs. OnceCell get_or_init only when original exact title call executed; first computation identical, subsequent canonical Bound borrowed, no visible identity. Actual route source frame if matching node key takes priority even same ID, unchanged. Native call via route_edges reverse loop and layout closure unchanged, locked route bypass. Actual solver/canvas comparison HOLD.

A labeled subgraph endpoint is valid input; the candidate generator can produce up to 16 attachment positions × 64 buses in the path search. That is an upper source bound, not proof all candidates reach this predicate in actual native rendering. In the isolated typed 1024-visit stress workloads exactly 939 calls reached the predicate before memoization and one after. Real solver reach frequency, total runtime, native frame rate and PSS are not measured.

## Evidence and method

Actual Rust release build: one job, offline locked dependency graph, 48.50 seconds. Separate System and Counting binaries from exact baseline geometry/text/entities/wide/types and extracted actual title_bounds, connector/contains and guard code; exact pinned regex family and unicode-segmentation. The fixture preprojects immutable keyed source frames with node precedence, not a substitute native solver; candidate points and title rectangle/predicate are real types and logic. Instrumentation for proof uses ordered Boolean trace, actual rectangle and owner witness, original Rc strong counts; timed path has no-op hooks. No artificial retention of title lines. Both actual independently-built binaries produced 19 byte-identical proof rows (986 bytes, SHA-256 `da7070602cb05ffe8c1303eb813bd29deef66a3065f380ec78525bdc50d1480b`), exact match to independent source-derived expected rows, zero stderr, exit 0.

Compiler inspection on exact System ELF (x86-64, objdump/nm): timed batch dispatch at 0xc7230 calls old loop at 0xc7274→0xc7940, old repeated loop calls real title_bounds at 0xc7a48→0xc84c0 and jumps back at 0xc7a7b. New dispatch 0xc7251→0xc7470; reached candidate tests initialized flag at 0xc7534 and branches to init only if absent, cold call 0xc75cf→0xd17d0→0xc84c0 at 0xd17dd; writes initialized tag at 0xd17ec and Bounds fields at 0xd17f6/0xd17ff. Thus expensive original computation is not eliminated in A and B reuses it, without forcing title allocations. This is diagnostic compiler output, not manual assembly in product code.

513 timing records + 152 Counting records, all 665 independently verified including ordered balanced A0/A1/B positions and AB/BA, metadata, proof witnesses, sums, COMPLETE, bytes, zero stderr, measured CPU5. Timing per case: nine independent within-trial A/A controls, B against within-trial mean A0/A1. Below/above denotes B strictly below/above both A controls. Median A and B are separate distributions; paired Δ is median within-pair ratio, not necessarily ratio of displayed medians. A/A is median absolute A0−A1 over their within-trial mean; worst is largest paired relative change. Host child CPU clock includes supervision boundary and cannot resolve tiny near-floor differences reliably. Wall is actual measured batch interval; divide both by exact reps. Counting separate allocator instrumentation, four independent AB/BA pairs, all four exact identical per arm; absolute allocator baseline/held/after/peak and cumulative requested counts/bytes are not process PSS. After equals baseline for every arm and case. No title computation cases have zero requests and baseline=held=peak=after.

### Timing (ns per typed search batch)

| Case | CPU A→B ns | CPU paired Δ% | CPU below/above both | CPU A/A% | CPU worst% | Wall A→B ns | Wall paired Δ% | Wall below/above both | Wall A/A% | Wall worst% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| no_frame | 6.219 → 5.704 | -8.28 | 3/3 | 7.95 | 19.06 | 4.843 → 4.975 | -2.68 | 5/2 | 6.70 | 33.64 |
| node_priority | 6.585 → 5.687 | -6.41 | 4/2 | 22.94 | 112.16 | 5.326 → 4.929 | -5.63 | 4/2 | 15.96 | 136.52 |
| no_points | 6.103 → 5.550 | 5.76 | 0/5 | 15.06 | 63.45 | 4.718 → 4.913 | 4.29 | 0/6 | 1.14 | 34.31 |
| blank | 5.992 → 5.589 | 3.72 | 1/4 | 24.39 | 35.61 | 4.837 → 4.966 | 2.77 | 0/6 | 4.55 | 40.24 |
| whitespace | 309.997 → 155.586 | -48.90 | 9/0 | 7.67 | -46.08 | 306.993 → 153.338 | -49.21 | 9/0 | 7.05 | -46.37 |
| first_hit | 291.624 → 301.489 | 2.44 | 4/5 | 5.08 | 61.57 | 288.992 → 295.667 | -0.88 | 4/4 | 5.09 | 61.51 |
| first_miss | 329.325 → 306.305 | -3.22 | 4/2 | 6.36 | 24.80 | 326.113 → 303.243 | -3.61 | 4/2 | 7.13 | 24.47 |
| bottom_hit | 305.029 → 315.630 | -0.83 | 4/4 | 4.98 | 13.90 | 302.167 → 312.417 | -0.74 | 4/4 | 5.01 | 13.86 |
| all_sides | 2133.449 → 323.995 | -84.87 | 9/0 | 5.41 | -83.63 | 2122.519 → 314.786 | -85.17 | 9/0 | 5.44 | -84.18 |
| mixed_guards | 922.072 → 304.876 | -66.94 | 8/1 | 6.34 | 6.10 | 914.553 → 298.595 | -67.33 | 8/1 | 6.33 | 6.08 |
| distinct_frame_key | 619.318 → 316.042 | -51.48 | 9/0 | 10.90 | -36.34 | 615.112 → 311.706 | -51.43 | 9/0 | 11.32 | -36.86 |
| reset | 1552.102 → 608.109 | -60.72 | 9/0 | 3.42 | -57.82 | 1546.037 → 601.747 | -61.04 | 9/0 | 3.78 | -57.73 |
| ascii64 | 324702.388 → 6063.575 | -98.15 | 9/0 | 10.36 | -97.86 | 324585.200 → 5622.550 | -98.29 | 9/0 | 10.01 | -98.03 |
| ascii256 | 1254255.300 → 8465.200 | -99.33 | 9/0 | 3.29 | -98.89 | 1255112.200 → 5954.900 | -99.53 | 9/0 | 3.33 | -99.14 |
| ascii1024 | 4834466.833 → 19940.000 | -99.60 | 9/0 | 2.91 | -99.57 | 4819949.333 → 8865.000 | -99.82 | 9/0 | 2.82 | -99.79 |
| unicode64 | 1477184.563 → 25509.125 | -98.28 | 9/0 | 2.36 | -97.27 | 1475832.225 → 24790.750 | -98.32 | 9/0 | 2.22 | -97.34 |
| unicode256 | 5895848.950 → 27638.600 | -99.52 | 9/0 | 2.04 | -97.72 | 5890848.600 → 24689.500 | -99.57 | 9/0 | 2.02 | -97.79 |
| unicode1024 | 23808581.500 → 39407.333 | -99.83 | 9/0 | 7.91 | -99.79 | 23789143.000 → 28186.333 | -99.88 | 9/0 | 7.88 | -99.84 |
| long_ascii64 | 314394.362 → 5906.475 | -98.15 | 9/0 | 3.24 | -97.36 | 313627.500 → 5453.775 | -98.27 | 9/0 | 3.19 | -98.06 |

### Counting (bytes except number of requests)

Each line is identical in all four independent pairs per arm; baseline/held/after are equal in both A and B, peak also unchanged. Requests and requested bytes are cumulative per batch, not retained allocations.

| Case | Baseline/held/after (A=B) | Peak (A=B) | Requests A→B | Requested bytes A→B |
|---|---:|---:|---:|---:|
| no_frame | 1091/1091/1091 | 1091 | 0 → 0 | 0 → 0 |
| node_priority | 1348/1348/1348 | 1348 | 0 → 0 | 0 → 0 |
| no_points | 1209/1209/1209 | 1209 | 0 → 0 | 0 → 0 |
| blank | 1216/1216/1216 | 1216 | 0 → 0 | 0 → 0 |
| whitespace | 46164/46164/46164 | 46360 | 6 → 3 | 488 → 244 |
| first_hit | 46233/46233/46233 | 46566 | 7 → 7 | 393 → 393 |
| first_miss | 46234/46234/46234 | 46567 | 7 → 7 | 393 → 393 |
| bottom_hit | 46234/46234/46234 | 46567 | 7 → 7 | 393 → 393 |
| all_sides | 46617/46617/46617 | 46950 | 49 → 7 | 2751 → 393 |
| mixed_guards | 46460/46460/46460 | 46793 | 21 → 7 | 1179 → 393 |
| distinct_frame_key | 46297/46297/46297 | 46630 | 14 → 7 | 786 → 393 |
| reset | 46874/46874/46874 | 47209 | 38 → 15 | 2019 → 804 |
| ascii64 | 57922/57922/57922 | 61762 | 6785 → 115 | 403088 → 6832 |
| ascii256 | 69955/69955/69955 | 73795 | 27025 → 115 | 1605520 → 6832 |
| ascii1024 | 118084/118084/118084 | 121924 | 107985 → 115 | 6415248 → 6832 |
| unicode64 | 57860/57860/57860 | 61572 | 26609 → 451 | 701392 → 11888 |
| unicode256 | 69893/69893/69893 | 73605 | 105985 → 451 | 2793680 → 11888 |
| unicode1024 | 118022/118022/118022 | 121734 | 423489 → 451 | 11162832 → 11888 |
| long_ascii64 | 58183/58183/58183 | 62535 | 6785 → 115 | 478608 → 8112 |

### Exact dynamic proof roster

| Case | Searches | Frame present | Raw bytes | Visits | Hits | A title computations | B title computations | Output witness | Bounds witness | Timing reps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| no_frame | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 20000 |
| node_priority | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 20000 |
| no_points | 1 | 1 | 5 | 1 | 0 | 0 | 0 | 1 | 0 | 20000 |
| blank | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 20000 |
| whitespace | 1 | 1 | 3 | 2 | 1 | 2 | 1 | 100002 | 10044 | 5000 |
| first_hit | 1 | 1 | 5 | 1 | 1 | 1 | 1 | 100001 | 10069 | 5000 |
| first_miss | 1 | 1 | 5 | 1 | 0 | 1 | 1 | 1 | 10069 | 5000 |
| bottom_hit | 1 | 1 | 5 | 1 | 1 | 1 | 1 | 100001 | 10186 | 5000 |
| all_sides | 1 | 1 | 5 | 7 | 2 | 7 | 1 | 200007 | 10069 | 1500 |
| mixed_guards | 1 | 1 | 5 | 5 | 2 | 3 | 1 | 200005 | 10069 | 2000 |
| distinct_frame_key | 1 | 1 | 5 | 2 | 1 | 2 | 1 | 100002 | 10069 | 3000 |
| reset | 2 | 2 | 12 | 5 | 3 | 5 | 2 | 300005 | 30290 | 2000 |
| ascii64 | 1 | 1 | 572 | 64 | 18 | 59 | 1 | 1800064 | 10309 | 40 |
| ascii256 | 1 | 1 | 572 | 256 | 66 | 235 | 1 | 6600256 | 10309 | 10 |
| ascii1024 | 1 | 1 | 572 | 1024 | 258 | 939 | 1 | 25801024 | 10309 | 3 |
| unicode64 | 1 | 1 | 508 | 64 | 12 | 59 | 1 | 1200064 | 10264 | 40 |
| unicode256 | 1 | 1 | 508 | 256 | 44 | 235 | 1 | 4400256 | 10264 | 10 |
| unicode1024 | 1 | 1 | 508 | 1024 | 172 | 939 | 1 | 17201024 | 10264 | 3 |
| long_ascii64 | 1 | 1 | 828 | 64 | 24 | 59 | 1 | 2400064 | 10389 | 40 |

## Interpretation and gates

All seven stress cases have 9/9 timing pairs below both A controls in CPU and wall. ASCII 1024: CPU 4.834 ms → 19.940 µs, wall 4.820 ms → 8.865 µs; 107,985 → 115 allocation requests, 6,415,248 → 6,832 cumulative bytes. Unicode 1024: CPU 23.809 ms → 39.407 µs (paired −99.83%), wall 23.789 ms → 28.186 µs; 423,489 → 451 requests, 11,162,832 → 11,888 cumulative bytes. Actual repeated 64 probes reach 59; Unicode 64 CPU 1.477 ms → 25.509 µs, ASCII 64 CPU 324.702 → 6.064 µs. No measured memory peak or held reduction; temporary allocations are eliminated repeatedly, but the first computation requires the same peak. No additive gain claim with existing text projection #3267 or other patches.

First twelve are ordinary controls. No stable adverse case meeting frozen gate (>5% paired median and all nine B slower than both A controls corroborated CPU and wall), no robust peak growth. There are directional tiny cases: no_points +5.76% paired CPU (5/9 above both) and +4.29% wall (6/9), absolute displayed medians differ by <1 ns; blank +3.72% CPU/+2.77% wall. One-hit CPU +2.44% paired, wall −0.88%, with +61.57%/61.51% individual worst outlier. Node priority near-floor worst +112% CPU/+137% wall; no-frame worst +19%/+34%. Ordinary all_sides CPU 2.133 → 0.324 µs (−84.87% paired), mixed guards −66.94% (8/9 below both, one +6.10% outlier), reset −60.72%. Single computation does not improve requests and may incur OnceCell flag/stack overhead. The synthetic typed stress values do not imply actual chart frequency or total speedup. Phase GO, native/solver/canvas HOLD.

## Exact artifact identities

Fixture common source SHA-256 `151682824393099f818bc14f4e927f141f6399eec40ff7bed6d410766cf7db90`; hardened runner 20915 bytes SHA-256 `816f7ad5d64de5e0992cfd98efe1a5701cf86c5128ab38036c44a3635d1bc46a`. Actual timing stdout 514 lines SHA-256 `e3569dd29ac72b29459e35eb77d07e3fb81a24f3a35116d968183c6b00781cf3`; Counting 153 lines SHA-256 `a27277b39a37e589b8a7eb9f31b5770fa0c7755be293f3426aad2dc2b35b134e`; each rc0, stderr empty. Both exact proof stdout match SHA above. Frozen stage identities (all 31, SHA-256); System ELF 2,907,128 bytes, Counting ELF 2,906,336 bytes.

| Artifact relative to isolated fixture | SHA-256 |
|---|---|
| `target/release/phase-timing` | `85e0487c0ddf253ec8c2590bedebe7e7b17f7aa0268911ccd6f28e515ea2aa1c` |
| `target/release/phase-counting` | `d97802b8c1882b187b27c5e63875920d96d6ccb02d721c39e6af4c20029609f8` |
| `build-argv.txt` | `5d656a550c38b33fc54c3fba5f48035f6ce9837de3111499de5db5dba31d5653` |
| `build.stderr` | `3f64178742503ecf8aa17c50c400fedb85909ec80d8738de1f80071a7560fdee` |
| `build.stdout` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `project/Cargo.lock` | `eb0fec2548f83d655f6c8df2ad41d18eee9f0d92019d06c7fa41d22f33edd44b` |
| `project/Cargo.toml` | `9db6e27d78449fa9b60cb1d9cf1bc678b56e1aba3e492c7eed045907c5263bcf` |
| `project/src/common.rs` | `151682824393099f818bc14f4e927f141f6399eec40ff7bed6d410766cf7db90` |
| `project/src/timing.rs` | `63d3f0e0517f09c3dc94efca17c029e3840613c62a5cec5ffdd52490959be591` |
| `project/src/counting.rs` | `dd0065eb2697a04a17175657784768e9cf22ba95d98132f96558836b5b88bae1` |
| `project/src/core/entities.rs` | `52bd41dad9f43f9ff6e4202824d0e9e246655817d05e7b84e1ea8584547a3595` |
| `project/src/core/geometry.rs` | `2b9ada1f742c02d063042debc66ea7ff8930cbaf05ef8e80cad08d7de408f3c2` |
| `project/src/core/mod.rs` | `ca8e262f95535c886a1639af1f8efd897d6532d33161bc4a910735a2bacb823a` |
| `project/src/core/text.rs` | `cc3dde7204223aede9b1161d04935815606db41590eda926e24f431c029df417` |
| `project/src/core/wide.rs` | `5b951954c48af7e4fc619329ade2354bd2e998c6b4921fbec88e6b24b2251615` |
| `project/src/flowchart/labels.rs` | `1652917b59e31382524cabee1935ba93a206896b544461fbf01827b869600d7d` |
| `project/src/flowchart/mod.rs` | `7200b961ef003a4d362e30f6fd53de864b1a272342ef68c09530a3af933c4716` |
| `project/src/flowchart/types.rs` | `b976ed88abeeecf0c95429f5848a34002015329b59e9f7bf0ab8701f00314b9f` |
| `cargo-home/registry/cache/index.crates.io-1949cf8c6b5b557f/aho-corasick-1.1.5.crate` | `c982642fa9e8606056828ee9a8505737230110bb1099153c79efe865c59d12ba` |
| `cargo-home/registry/cache/index.crates.io-1949cf8c6b5b557f/memchr-2.8.3.crate` | `cf8baf1c55e62ffcace7a9f06f4bd9cd3f0c4beb022d3b367256b91b87513d98` |
| `cargo-home/registry/cache/index.crates.io-1949cf8c6b5b557f/regex-1.13.1.crate` | `f020237b6c8eed93db2e2cb53c00c60a8e1bc73da7d073199a1180401450218d` |
| `cargo-home/registry/cache/index.crates.io-1949cf8c6b5b557f/regex-automata-0.4.18.crate` | `ad8553b9b26413251cbf30e620595c7a41b3887f03da04579c0e6b0d6a06b4b2` |
| `cargo-home/registry/cache/index.crates.io-1949cf8c6b5b557f/regex-syntax-0.8.11.crate` | `d6f6ff9a378485b298a5286656da665ba74413d36db0979633275d2e708145d4` |
| `cargo-home/registry/cache/index.crates.io-1949cf8c6b5b557f/unicode-segmentation-1.13.3.crate` | `c6f5d3c3b1bf09027a88a6bc961fc00497d651009560b5463668dc81b0fa87a8` |
| `cargo-home/registry/index/index.crates.io-1949cf8c6b5b557f/.cache/re/ge/regex` | `828206445ae8033b9013758d4fe951008e175a88e012afecf3c2b7a098648625` |
| `cargo-home/registry/index/index.crates.io-1949cf8c6b5b557f/.cache/re/ge/regex-automata` | `a2e7d02e545bcaff65aa1ee13adad24927672a6bb423fda8beedfaadbce59bd0` |
| `cargo-home/registry/index/index.crates.io-1949cf8c6b5b557f/.cache/re/ge/regex-syntax` | `a418b671215a6eb058b07db4a18a899fea83a7d021f1c75e0cf69acbf9664ca5` |
| `cargo-home/registry/index/index.crates.io-1949cf8c6b5b557f/.cache/ah/o-/aho-corasick` | `4156441537976dd99ca731553d93c89db304ba7bc2213fbbe058ba93ab698619` |
| `cargo-home/registry/index/index.crates.io-1949cf8c6b5b557f/.cache/me/mc/memchr` | `28ca091d1038b54f19f9fcb457d6899154b85c10e3620cdc7e24d65e66fb5695` |
| `cargo-home/registry/index/index.crates.io-1949cf8c6b5b557f/.cache/un/ic/unicode-segmentation` | `f57aba702941d9ade9e53ec867d2517ee11c7038915fa409ae71b2dcccecf34b` |
| `cargo-home/registry/index/index.crates.io-1949cf8c6b5b557f/config.json` | `5b943a2c6f7eb743f7308aba07bdbb47d9ae44aafecd832d7f15df186afbafb3` |

## Reproduction and remaining native acceptance

Exact standalone candidate applies to stated base, cumulative variant to refreshed prior patch sequence only. Use the retained fixture source, exact Cargo.lock, exact six cached dependency archives/index, Rust 1.100.1, `cargo build --offline --locked --release --bins --jobs 1`. Verify both typed proofs, then hardened runner for ordered separate System/Counting, each fresh mode output and exact artifact verification before/after. The exact raw identities and 19 case metadata above must match when comparing this captured run; future timing raw bytes will naturally differ. Do not replace missing native dependencies with stubs. Native capture gate remains the one described in [DOT #3267](https://github.com/Qweasd123tg/proteus-modules-dot/pull/3267): complete Mermaid solver route/canvas cells/styles exact equivalence, ordinary and repeated legal source-frame labels, actual candidate reach frequency and native CPU/RAM controls. No full native run here. Verify no interaction with previously accepted count-only, owner and label/buses changes at the exact current composed baseline; never add isolated ratios.

No production mutation, app branch push or new accepted patch number from this report.
