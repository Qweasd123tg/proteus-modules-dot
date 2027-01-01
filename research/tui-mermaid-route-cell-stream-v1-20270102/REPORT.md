# TUI Mermaid: stream the route-cell collision predicate

Status: isolated GO under frozen gate; full native solver/render HOLD. Safe Rust, no protocol/API, no route decision/limit/ownership change, no accepted numbered patch or combined application speedup assertion.

## Exact source

TUI base `27ce6da4fce8441bf6b4a56fea8926b9773da2f7`; AGENTS blob `e70a46b3e8907b472a6594868efb447192146d12`.
- `packages/cli-rs/crates/mermaid/src/core/geometry.rs` original blob `8bcf373311207dfd41f712f879c099506d78b897`
- `packages/cli-rs/crates/mermaid/src/flowchart/routing.rs` original blob `53b40185aa294439cb144787f781fd83769e3791`
Standalone patch 2790 bytes SHA-256 `d53ef34a6d1616289b4676478a6855ba7ac4229a7036f45eb215f4ee977913a0`; cumulative patch 2802 bytes SHA-256 `3029f63bbb6d487fc740dfe10f21e6bc8589a66cb333999c8ff3f038cc13c69c`. Exact baseline standalone and exact refreshed cumulative offsets after #3265 line count, #3270 route-edge owner, #3271 label point, #3274 lazy buses, #3275 source frame title; exact strict source application and reverse verified both files. #3267 text and #3269 outer layout separate/disjoint. #3272 occupancy report-only HOLD not required. No app branch changes. Existing collector byte-identical.

New crate-private pure geometry orthogonal_path_any(points, predicate) performs identical traversal to original orthogonal_path_points, replacing the full temporary Vec and its subsequent iter().any only at avoid_node_obstacles intersects_routing after unchanged structural and endpoint_conflicts guards. `routes_at` existing HashMap<Point, Vec<&Route>> construction at routing.rs855–858 is unchanged; original collector remains used by it and all other callers. Actual endpoint_disjoint(left,right) four String inequality checks remains unchanged. B reads cell by value and borrows stack Point for `routes_at.get(&cell)`, same Eq/Hash as borrowed Vec element, same ordered per-cell route slice and same duplicates. No route selection, mutation, budgets, owner or locking changes; no authority/security/API/IPC/tool behavior.
For every windows(2) pair, both call actual direction_between. Duplicate endpoints and diagonals return None, skip entire segment, do not set started. Before first valid segment old path.is_empty() exactly corresponds to !started. A valid segment necessarily has nonzero integer distance, visits from inclusive if first valid, else starts from one step toward to, ends inclusive. After first valid segment at least one cell exists and started=true forever even if invalid gaps intervene; old and new both omit the from-cell of each subsequent *valid* segment, even if disconnected following a diagonal. Cells revisited by reverse/junction or loop remain duplicates in identical order. Empty/single/zero/diagonal-only => no predicate and false. Each visited point advances one unit toward bounded i32 endpoint (no new overflow relative original). On true, B returns at same first matching cell as old `.iter().any`, skips only unobservable subsequent collector writes/increments; predicate is read-only map lookup and pure endpoint_disjoint. Endpoint_conflicts remains first and gates this phase; no suppression of actual solver work except unused Vec construction. Existing collector kept byte identical deliberately, no forced abstraction or extra direction scan. Native route decision/geometry equality remains HOLD pending tests.
CANDIDATE_BUDGET=1024 actual, up to16 attachment positions and four lists each capped16 => up to64 buses; self-loop similarly candidate generation. This does not imply 1024 calls reach this exact predicate. A typed 256-cell candidate uses at least 2048B logical Point payload, plus Vec capacity/realloc churn; over 1024 actual reached probes that is 2,097,152B payload materialized cumulatively (source arithmetic, not PSS or measured requests). New streaming removes candidate-cell Vec completely; still builds candidate points and existing route occupancy, no claim their peak changes. Hit at first cell may skip remaining 255 steps and all writes; late/no-hit preserves all map lookup order and number, ordinary small one-cell-ish minimum valid two cells, first/last/no hit, empty and invalid controls critical. 64/256/1024 typed probes are scaled source legal stress, actual native reach unknown. Existing compiler might optimize collector allocation; independent exact optimized ELF MUST prove old actual vector remains and new no candidate collection; if absent HOLD.

## Actual evidence and measurement scope

Actual one-job release build, 4.10 seconds, exact locked no-dependency std-only graph on Rust 1.100.1. Full actual geometry and types, the exact candidate predicate, real Edge/Route/Rc and std HashMap<Point, Vec<&Route>> containing actual ordered refs. Prepared other-route map remains shared for both implementations during verification; independent timed children use ordinary RandomState seeds and same map contents, not identical hash layout. No structural or endpoint guards, solver work, map construction, native canvas rendering, or candidate generation inside measured bracket: only reached path-cell collision predicate and Boolean result. Reference independently enumerates integer coordinates; actual full visit sequence, short-circuit prefix, route index/duplicate checks, result, Rc counts and pointer identity against immutable map verified. No forced candidate Vec lifetime, no proof instrumentation in timed phase. Actual 23 proof rows match independent source-derived expectations byte-for-byte in both binaries (1308 bytes SHA-256 `422ca463d7f62d82cb2a795395ba3b26af208c20a3267cad577514dcef3ed07e`, exit0, stderr0).

Machine code, actual System ELF x86-64: timed batch dispatcher 0x187ea calls old loop 0x188e0 and its per-candidate 0x189d4 calls orthogonal_path_points 0x1eb00, which performs RawVec<Point>::grow_one at 0x1ec19→0x1f990, stores x/y into vector at 0x1ec23/0x1ec28 and repeats at 0x1ec35/0x1ec3c. New 0x187bc→0x18870, 0x188af→0x1db60 streaming path routine; its only calls within 0x1db60..0x1e120 are four bcmp endpoint comparisons (0x1df4c/0x1df73/0x1df9b/0x1dfc5), no collector or allocation call. Thus actual original work is not optimized away, and candidate eliminates it. Existing occupancy map construction still uses original collector; not part of claimed saving. Compiler diagnostics only, no handwritten assembly.

621 timing and 184 Counting records (805 data rows) independently checked exact hashes, ordered A0/A1/B or AB/BA positions, metadata, witnesses, sums, COMPLETE records, CPU5 and empty stderr. Timing measured at true process CPU clock and batch wall interval, per batch divided by reps. Separate distributions of median A (within-trial mean A0/A1) and B; paired Δ is median of within-trial relative ratio and may differ from displayed median ratio. Below/above both means B strictly below/above each A control. A/A median relative absolute variation; worst maximum paired Δ. Counting: four paired records per arm, all four identical in each case; absolute requested allocation baseline/held/after/peak, cumulative requests/bytes, not process PSS. All predicates consumed before sink; held=after=baseline in every case; old temporary collector peak captured by allocator, not artificially retained. B has zero requests and peak equals baseline in every case; both A and B zero for no valid cells.

### Timing, ns per batch

| Case | CPU A→B ns | CPU paired Δ% | CPU below/above both | CPU A/A% | CPU worst% | Wall A→B ns | Wall paired Δ% | Wall below/above both | Wall A/A% | Wall worst% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| empty | 8.574 → 5.511 | -34.95 | 8/1 | 8.48 | 616.46 | 8.056 → 4.996 | -36.28 | 8/1 | 10.80 | 652.84 |
| single | 8.189 → 5.449 | -32.14 | 9/0 | 10.94 | -26.87 | 7.682 → 4.974 | -34.06 | 9/0 | 11.85 | -30.02 |
| invalid_only | 11.615 → 9.918 | -12.76 | 7/2 | 17.31 | 116.49 | 11.098 → 9.354 | -14.59 | 7/2 | 17.92 | 120.15 |
| tiny_empty_map | 26.810 → 8.800 | -67.18 | 9/0 | 5.54 | -31.42 | 26.020 → 8.286 | -67.40 | 9/0 | 5.25 | -32.73 |
| tiny_miss | 52.481 → 37.934 | -32.47 | 8/1 | 2.30 | 106.19 | 51.497 → 36.914 | -33.02 | 8/1 | 2.72 | 111.98 |
| tiny_first | 47.415 → 24.719 | -48.99 | 9/0 | 8.23 | -41.12 | 46.223 → 23.561 | -50.61 | 9/0 | 8.29 | -41.90 |
| tiny_final | 57.379 → 33.455 | -42.19 | 9/0 | 3.92 | -39.23 | 56.260 → 32.468 | -43.38 | 9/0 | 3.43 | -39.42 |
| tiny_shared | 65.081 → 40.974 | -39.72 | 8/1 | 2.52 | 235.35 | 63.962 → 39.971 | -40.14 | 8/1 | 3.27 | 237.99 |
| junction | 103.157 → 54.773 | -47.09 | 9/0 | 4.72 | -7.77 | 101.993 → 53.687 | -47.54 | 9/0 | 4.94 | -8.29 |
| invalid_gap | 107.385 → 57.043 | -45.64 | 8/1 | 4.71 | 18.25 | 104.772 → 55.013 | -46.46 | 8/1 | 5.78 | 18.35 |
| reverse_revisit | 193.504 → 112.743 | -41.55 | 8/1 | 6.07 | 28.54 | 191.908 → 110.873 | -41.90 | 8/1 | 7.00 | 28.59 |
| negative | 238.384 → 149.924 | -34.43 | 9/0 | 3.30 | -14.31 | 237.394 → 147.636 | -34.93 | 9/0 | 3.62 | -14.71 |
| edge_near | 113.048 → 67.013 | -43.18 | 9/0 | 5.89 | -36.69 | 110.915 → 65.050 | -43.63 | 9/0 | 5.93 | -37.62 |
| dense_order | 107.340 → 51.839 | -49.94 | 8/1 | 12.61 | 12.31 | 105.180 → 49.904 | -51.07 | 8/1 | 12.26 | 12.18 |
| long_first | 511.206 → 26.590 | -95.00 | 9/0 | 3.69 | -92.19 | 508.894 → 22.243 | -95.75 | 9/0 | 3.47 | -92.95 |
| long_late | 2999.334 → 2710.645 | -10.04 | 8/0 | 3.18 | 0.65 | 3001.208 → 2705.215 | -9.56 | 8/0 | 2.22 | 0.66 |
| long_final | 2989.072 → 2710.725 | -9.27 | 7/1 | 3.41 | 14.30 | 2984.968 → 2706.264 | -9.29 | 7/1 | 3.24 | 14.22 |
| long_miss | 3012.988 → 2740.780 | -10.20 | 8/1 | 7.57 | 186.16 | 3006.636 → 2733.380 | -8.15 | 7/1 | 7.73 | 240.42 |
| bent_miss | 5122.145 → 4365.636 | -12.11 | 7/0 | 9.78 | 5.96 | 5122.045 → 4371.352 | -10.70 | 7/0 | 5.23 | 5.84 |
| loop_late | 11671.992 → 9344.710 | -10.16 | 6/2 | 11.34 | 35.64 | 11627.938 → 9299.282 | -9.76 | 6/2 | 11.31 | 36.52 |
| batch64_first | 26310.905 → 1160.300 | -95.71 | 9/0 | 9.12 | -95.30 | 26162.715 → 1037.120 | -96.03 | 9/0 | 9.36 | -95.77 |
| batch256_late | 770477.883 → 694417.000 | -10.88 | 8/0 | 4.30 | -5.85 | 769586.633 → 693221.100 | -10.93 | 8/0 | 4.36 | -5.86 |
| batch1024_miss | 3251066.688 → 2990611.750 | -7.68 | 8/1 | 1.15 | 11.44 | 3237236.875 → 2984977.000 | -7.79 | 8/1 | 1.21 | 11.40 |

### Counting, bytes except requests

All four AB/BA pairs identical per arm. Baseline/held/after A=B in all cases; peak A/B shown absolute and temporary extra shown separately. Requested cumulative bytes count every successful allocation/reallocation request including replacement capacities, not retained bytes.

| Case | Baseline/held/after A=B | Peak A→B | Extra peak A→B | Requests A→B | Requested bytes A→B |
|---|---:|---:|---:|---:|---:|---:|
| empty | 1077/1077/1077 | 1077 → 1077 | 0 → 0 | 0 → 0 | 0 → 0 |
| single | 1086/1086/1086 | 1086 → 1086 | 0 → 0 | 0 → 0 | 0 → 0 |
| invalid_only | 1116/1116/1116 | 1116 → 1116 | 0 → 0 | 0 → 0 | 0 → 0 |
| tiny_empty_map | 1102/1102/1102 | 1134 → 1102 | 32 → 0 | 1 → 0 | 32 → 0 |
| tiny_miss | 1667/1667/1667 | 1699 → 1667 | 32 → 0 | 1 → 0 | 32 → 0 |
| tiny_first | 1668/1668/1668 | 1700 → 1668 | 32 → 0 | 1 → 0 | 32 → 0 |
| tiny_final | 1668/1668/1668 | 1700 → 1668 | 32 → 0 | 1 → 0 | 32 → 0 |
| tiny_shared | 2025/2025/2025 | 2057 → 2025 | 32 → 0 | 1 → 0 | 32 → 0 |
| junction | 1674/1674/1674 | 1738 → 1674 | 64 → 0 | 2 → 0 | 96 → 0 |
| invalid_gap | 2031/2031/2031 | 2095 → 2031 | 64 → 0 | 2 → 0 | 96 → 0 |
| reverse_revisit | 2048/2048/2048 | 2176 → 2048 | 128 → 0 | 3 → 0 | 224 → 0 |
| negative | 1682/1682/1682 | 1810 → 1682 | 128 → 0 | 3 → 0 | 224 → 0 |
| edge_near | 1675/1675/1675 | 1739 → 1675 | 64 → 0 | 2 → 0 | 96 → 0 |
| dense_order | 2492/2492/2492 | 2556 → 2492 | 64 → 0 | 2 → 0 | 96 → 0 |
| long_first | 1668/1668/1668 | 3716 → 1668 | 2048 → 0 | 7 → 0 | 4064 → 0 |
| long_late | 1667/1667/1667 | 3715 → 1667 | 2048 → 0 | 7 → 0 | 4064 → 0 |
| long_final | 1668/1668/1668 | 3716 → 1668 | 2048 → 0 | 7 → 0 | 4064 → 0 |
| long_miss | 2026/2026/2026 | 4074 → 2026 | 2048 → 0 | 7 → 0 | 4064 → 0 |
| bent_miss | 2039/2039/2039 | 6135 → 2039 | 4096 → 0 | 8 → 0 | 8160 → 0 |
| loop_late | 2058/2058/2058 | 10250 → 2058 | 8192 → 0 | 9 → 0 | 16352 → 0 |
| batch64_first | 5559/5559/5559 | 7607 → 5559 | 2048 → 0 | 448 → 0 | 260096 → 0 |
| batch256_late | 17847/17847/17847 | 19895 → 17847 | 2048 → 0 | 1792 → 0 | 1040384 → 0 |
| batch1024_miss | 67359/67359/67359 | 69407 → 67359 | 2048 → 0 | 7168 → 0 | 4161536 → 0 |

### Actual proof roster

| Case | Candidates | Other routes | Map cells | Ordered entries | Full cells | Prefix cells | Route checks | Hits | Result witness | Trace witness | Reps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| empty | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 20000 |
| single | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 20000 |
| invalid_only | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 20000 |
| tiny_empty_map | 1 | 0 | 0 | 0 | 2 | 2 | 0 | 0 | 1 | 149 | 20000 |
| tiny_miss | 1 | 1 | 3 | 3 | 2 | 2 | 0 | 0 | 1 | 149 | 10000 |
| tiny_first | 1 | 1 | 3 | 3 | 2 | 1 | 1 | 1 | 100001 | 181 | 10000 |
| tiny_final | 1 | 1 | 3 | 3 | 2 | 2 | 1 | 1 | 100001 | 19586 | 10000 |
| tiny_shared | 1 | 2 | 6 | 6 | 2 | 2 | 2 | 0 | 1 | 2563653 | 10000 |
| junction | 1 | 1 | 3 | 3 | 6 | 4 | 1 | 1 | 100001 | 335573107 | 10000 |
| invalid_gap | 1 | 2 | 5 | 6 | 5 | 4 | 1 | 1 | 100001 | 69812102 | 5000 |
| reverse_revisit | 1 | 2 | 6 | 6 | 9 | 8 | 3 | 1 | 100001 | 346398571 | 5000 |
| negative | 1 | 1 | 3 | 3 | 13 | 13 | 1 | 1 | 100001 | 493711763 | 5000 |
| edge_near | 1 | 1 | 3 | 3 | 6 | 5 | 1 | 1 | 100001 | 835868837 | 5000 |
| dense_order | 1 | 5 | 3 | 17 | 5 | 2 | 5 | 1 | 100001 | 15825173 | 5000 |
| long_first | 1 | 1 | 3 | 3 | 256 | 1 | 1 | 1 | 100001 | 181 | 3000 |
| long_late | 1 | 1 | 3 | 3 | 256 | 251 | 1 | 1 | 100001 | 873380571 | 3000 |
| long_final | 1 | 1 | 3 | 3 | 256 | 256 | 1 | 1 | 100001 | 551406109 | 3000 |
| long_miss | 1 | 2 | 6 | 6 | 256 | 256 | 1 | 0 | 1 | 551403950 | 3000 |
| bent_miss | 1 | 2 | 6 | 6 | 385 | 385 | 4 | 0 | 1 | 432882771 | 500 |
| loop_late | 1 | 2 | 6 | 6 | 833 | 833 | 2 | 1 | 100001 | 221252149 | 500 |
| batch64_first | 64 | 1 | 3 | 3 | 16384 | 64 | 64 | 64 | 6400064 | 546120136 | 100 |
| batch256_late | 256 | 1 | 3 | 3 | 65536 | 64256 | 256 | 256 | 25600256 | 360457636 | 30 |
| batch1024_miss | 1024 | 2 | 6 | 6 | 262144 | 262144 | 1024 | 0 | 1024 | 793571042 | 8 |

## Results and caveats

All 23 paired CPU and wall medians improved; no stable material ordinary regression (>5% median, all nine B slower than both A controls corroborated CPU+wall) and no robust peak growth. The first fourteen are ordinary/robustness controls, including edge-near i32 coordinates and invalid gaps (helper correctness, not ordinary native layout distribution). Tiny first 47.41→24.72 ns CPU, tiny miss 52.48→37.93 ns, tiny shared endpoints 65.08→40.97 ns, dense ordered refs 107.34→51.84 ns. Large first-hit case skips unvisited candidate cells without skipping any needed predicate: 64×256 full=16,384 vs prefix=64, CPU 26.31→1.160 µs (paired −95.71%, 9/9 below both), requests 448→0, cumulative bytes 260,096→0, extra peak 2048→0 B. 256×256 late: CPU 770.48→694.42 µs (−10.88% paired, 8/9 below both), requests 1792→0, bytes 1,040,384→0, peak extra 2048→0 B. 1024×256 full misses: CPU 3.251→2.991 ms (paired −7.68%, 8/9 below both), requests 7168→0, bytes 4,161,536→0; extra peak 2048→0 B. 833-cell loop late: CPU 11.672→9.345 µs, requested 16,352→0 bytes and extra peak 8192→0 B, 6/9 below both. Miss/late cannot skip required cell lookup, so gains much smaller than early-hit. Retained memory unchanged.

Noisy individual adverse results are visible, despite all paired median gains. Near-floor empty CPU worst +616.46%, wall +652.84%, one trial above both; invalid-only worst +116.49%/+120.15%; tiny miss +106.19%/+111.98%; tiny shared +235.35%/+237.99%; long miss +186.16%/+240.42%; loop late +35.64%/+36.52% with two trials above both. No deletion of samples; live map seed and host noise among separate processes may affect timings, not proved causal. Native actual route candidate number/reach/frequency and overall layout workload unknown; do not use isolated × ratios as application, Canvas, FPS or PSS gains, and do not add to other isolated results.

## Exact source/build/evidence identities

Fixture nine sources and five build/ELF hashes below. System ELF 522,552 bytes, Counting ELF 516,240 bytes. Runner 19496 bytes SHA-256 `93879685754a5144a981b733cd4a3f05eaa7d6d7f4a2172e341e13c8f53df573`. Timing stdout 622 lines SHA-256 `4b4354d128a2b61f5d7b464f51aa3067316c241230a27689d7c0092c151b83e3`, Counting 185 lines SHA-256 `6fd9c6c0aebeeb0d62a237a48fa577423dc3c3a86e3b906d9ceaff44a2c2d3f1`, both rc0 empty stderr. Both verify 1308 bytes exact proof hash above, empty stderr.

| Artifact | SHA-256 |
|---|---|
| `target/release/phase-timing` | `3c8162addf2dccf18987493fa4cd2ad59eb7bbe80e848e22ad168d679609b209` |
| `target/release/phase-counting` | `1136e331c5ba84dad4941bde699b57baabe336a1d8eac60fd1e20dc5c3b4ca90` |
| `build-argv.txt` | `9d7cee27855c06a0a4ec72247dc7a58b24cbdf2a6728613c6be597e20ee7be67` |
| `build.stderr` | `77c164fd2d87c013653ed773740b9e528a2497f6384e067f2b38e9c9ffc33c58` |
| `build.stdout` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `project/Cargo.toml` | `ac1847f99a0f70b00bc59b1381edde8d5cec13d6c3ecd4863b1fb8b0074808c1` |
| `project/Cargo.lock` | `0eeba0407f4c3340264a735be0ce2e24f2dd9be253360f47b4145f9591b9c33d` |
| `project/src/timing.rs` | `63d3f0e0517f09c3dc94efca17c029e3840613c62a5cec5ffdd52490959be591` |
| `project/src/counting.rs` | `dd0065eb2697a04a17175657784768e9cf22ba95d98132f96558836b5b88bae1` |
| `project/src/core/mod.rs` | `f2f0fd74757dd02f022e80b4009c1bb1ce5bc49f1a7d717a7a67ed4172a64aba` |
| `project/src/flowchart/mod.rs` | `97d44f2fb0ef7fb79cc8f7c04438d34bc262a99774abb427cd310bceb56c7107` |
| `project/src/common.rs` | `6cee41d2cd0fc366585cd6d8635d06dd5f97506d973fd6f503003d69bd4263fc` |
| `project/src/core/geometry.rs` | `abcb5408c3c6a73fa2813b966bd6918fe49bd7241d7cf4a1e027d924f6028078` |
| `project/src/flowchart/types.rs` | `b976ed88abeeecf0c95429f5848a34002015329b59e9f7bf0ab8701f00314b9f` |

## Reproduction and pending gate

Exact candidate standalone and separately refreshed cumulative offsets. Use retained exact fixture source + Cargo.lock, Rust 1.100.1, `cargo build --offline --locked --release --bins --jobs 1` with unique private stage and empty dependency home. Verify both proof outputs; frozen hardened runner with separate System/Counting output directories, private empty child cwd/env, bounded own-child supervision and exact pre/post artifact verification. Future timing bytes need not match historical captures. Full native route/solver/Canvas cell/style equivalence and actual candidate reach profiling still required under [DOT #3267](https://github.com/Qweasd123tg/proteus-modules-dot/pull/3267). Do not replace unavailable native graph with stubs. No native rerun, application branch push, production mutation, or new accepted patch number from this report.
