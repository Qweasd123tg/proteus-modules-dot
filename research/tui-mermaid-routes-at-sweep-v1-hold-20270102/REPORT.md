# TUI Mermaid route occupancy sweep V1 — negative result

**HOLD. Isolated phase only, not a ready patch.** Large paths showed substantial CPU and allocation churn gains, but the frozen ordinary gate failed and one dense-update case raised requested peak. No accepted number, no native or app claim.

## Candidate hypothesis and source identity
Repo `Proteus-harness/Proteus-tui`, base `27ce6da4fce8441bf6b4a56fea8926b9773da2f7`; AGENTS blob `e70a46b3e8907b472a6594868efb447192146d12`. One source file `packages/cli-rs/crates/mermaid/src/flowchart/routing.rs`, before blob `53b40185aa294439cb144787f781fd83769e3791`. Source-only standalone diff 5312 B SHA-256 `3cf85c39fb7972e3097ac43da5c83c8f866bc29b2616887775170b4f45745e88`; cumulative source diff 5303 B SHA-256 `98bd9c0612eea21f8d267ff51bde793c2cf60150b71c31ba17e8b0dfef042e43` after #3265+#3270+#3271. Both source strict forward/reverse independently verified; current HOLD means neither should be presented as ready. #3269 outer owner and #3267 text separately, no additive claim.

Original reverse resolver reconstructs cell→ordered route references map for each unlocked route. Candidate carries invocation-local cell→route-position vector map excluding current route, drops it before label-overlap phase. Initial map stores actual ordered cell multiplicity; advance removes next current route from old cells (including all duplicate occurrences, empty entries deleted), inserts previously resolved route's updated cells in ascending index order; locked route IDs bypass unchanged. Endpoint-disjoint predicate unchanged. Geometry, route selection, other overlap predicates, budgets, limits and APIs unchanged. Original pointer-map rebuild path retained when ≤2 routes or ≤1 unlocked; candidate has extra preflight to identify two unlocked routes. No permanent cache or global state. On dense changes, vector capacity can persist despite current map content exact; this is a candidate-specific risk, not a source guarantee of lower peak.

## Isolated actual proof
Genuine complete source geometry/types modules, actual orthogonal_path_points (duplicate/zero/diagonal semantics), endpoint_disjoint, exact old/new maps/lookup/reverse update. Prepared typed probe paths and predetermined replacement routes; actual geometry solver is not executed. Both arms include common initial route vector and replacement clone; app already owns input routes, so this is a specific phase including common fixture setup. Pure parity compares actual old pointer map per reverse query to exact ordered route-index membership/multiplicity, query Boolean trace, locked sequence, and actual final Route values/Rc owner equality. No artificial map retention in timed branch.

Both release verifiers exit0, 19 exact rows, 1,025 B each SHA-256 `6ea2512f2c3e64243f8083740cd08cbcd09e10a440835e081b966c6c4d11bb8b`, zero stderr. All rows independently reconstructed with read-only arithmetic model of source geometry/queries/updates; exact match. Columns case, routes, unlocked, query witness (hits×1000+routes), original/candidate cell expansion visits, max keys/members/max cell occupancy, reps:
```
VERIFIED empty 0 0 0 0 0 0 0 0 30000
VERIFIED one 1 1 1 0 0 0 0 0 10000
VERIFIED two 2 2 2 16 16 8 8 1 3000
VERIFIED three 3 3 1003 48 48 16 16 1 1500
VERIFIED all_locked_three 3 0 3 0 0 0 0 0 1500
VERIFIED one_unlocked_three 3 1 1003 16 16 16 16 1 1500
VERIFIED two_unlocked_three 3 2 1003 32 32 16 16 1 1500
VERIFIED duplicate_locked_ids 4 2 1004 48 40 24 24 1 1000
VERIFIED duplicate_rc_loops 4 4 9004 230 175 26 60 5 1000
VERIFIED degenerate_diagonal 4 4 4004 66 50 12 22 4 1000
VERIFIED shared_endpoints 12 12 12 8448 2112 64 704 11 200
VERIFIED sparse64 64 64 1064 32256 1512 504 504 1 20
VERIFIED sparse128 128 128 1128 130048 3048 1016 1016 1 8
VERIFIED sparse128_updates 128 128 1128 130048 3048 1016 1016 1 8
VERIFIED dense64 64 64 128064 258048 12096 64 4032 63 20
VERIFIED dense64_updates 64 64 131064 258048 12096 4032 4032 63 20
VERIFIED highwater64 64 64 16064 133056 8190 4032 4032 1 4
VERIFIED changed_overlap64 64 64 51064 196544 10174 4032 4032 1 4
VERIFIED locked_sparse64 64 2 1064 1008 520 504 504 1 20
```
Sparse128 old130,048 → new3,048 cell visits is source/fixture arithmetic, not app speed. Ordinary3 unchanged48→48, two16→16. Actual native route/canvas not tested.

## Timing and ordinary controls
513 timing rows plus COMPLETE, nine balanced independent A0/A1/B triples per case. Times µs per whole prepared occupancy batch; A median of within-pair A0/A1 arithmetic means, B median B. Paired Δ median B/mean(A0,A1)−1, wins/losses below/above both, A/A median absolute spread, worst largest paired %. Actual CPU clock includes host synchronization floor, especially empty case.

| Case | CPU A → B µs | CPU paired Δ | CPU W/L | CPU A/A | CPU worst | Wall A → B µs | Wall paired Δ | Wall W/L | Wall A/A | Wall worst |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| empty | 0.007 → 0.008 | +11.20% | 1/6 | +2.42% | +25.64% | 0.007 → 0.008 | +11.21% | 1/6 | +1.72% | +27.41% |
| one | 0.364 → 0.353 | +1.60% | 0/5 | +8.10% | +104.43% | 0.363 → 0.375 | +7.50% | 0/5 | +7.80% | +105.44% |
| two | 3.797 → 3.763 | +0.85% | 2/3 | +5.05% | +4.62% | 3.794 → 3.751 | +0.89% | 2/3 | +5.74% | +4.61% |
| three | 8.415 → 6.849 | -18.73% | 9/0 | +3.82% | -8.60% | 8.396 → 6.828 | -18.87% | 9/0 | +4.13% | -8.60% |
| all_locked_three | 0.112 → 0.174 | +57.30% | 0/9 | +2.58% | +273.92% | 0.104 → 0.166 | +58.37% | 0/9 | +1.69% | +293.30% |
| one_unlocked_three | 2.726 → 2.665 | -2.49% | 4/3 | +7.78% | +25.24% | 2.692 → 2.652 | -0.12% | 4/4 | +8.19% | +27.47% |
| two_unlocked_three | 5.691 → 5.025 | -11.01% | 9/0 | +6.33% | -6.96% | 5.675 → 5.026 | -11.03% | 9/0 | +6.21% | -7.40% |
| duplicate_locked_ids | 7.423 → 6.250 | -17.43% | 8/0 | +7.32% | -4.24% | 7.356 → 6.224 | -17.40% | 8/0 | +7.20% | -4.04% |
| duplicate_rc_loops | 18.643 → 12.606 | -30.34% | 9/0 | +3.98% | -12.09% | 18.614 → 12.569 | -30.35% | 9/0 | +3.97% | -12.11% |
| degenerate_diagonal | 9.081 → 7.376 | -18.38% | 9/0 | +8.13% | -14.62% | 9.063 → 7.368 | -18.13% | 9/0 | +7.99% | -14.47% |
| shared_endpoints | 426.668 → 170.986 | -60.18% | 9/0 | +1.84% | -53.44% | 426.491 → 170.766 | -60.21% | 9/0 | +1.84% | -53.47% |
| sparse64 | 4326.300 → 195.466 | -95.54% | 9/0 | +2.65% | -95.23% | 4323.985 → 191.211 | -95.59% | 9/0 | +2.66% | -95.27% |
| sparse128 | 17022.210 → 403.913 | -97.62% | 9/0 | +2.42% | -97.35% | 17041.383 → 397.525 | -97.67% | 9/0 | +2.42% | -97.38% |
| sparse128_updates | 16908.313 → 391.786 | -97.65% | 9/0 | +1.59% | -97.21% | 16895.568 → 386.467 | -97.68% | 9/0 | +2.52% | -97.24% |
| dense64 | 7490.532 → 614.572 | -91.80% | 9/0 | +1.28% | -90.60% | 7563.453 → 614.139 | -91.88% | 9/0 | +1.46% | -90.64% |
| dense64_updates | 19083.336 → 897.025 | -95.32% | 9/0 | +2.56% | -93.77% | 19146.532 → 894.378 | -95.39% | 9/0 | +2.57% | -93.79% |
| highwater64 | 15895.105 → 920.505 | -94.15% | 9/0 | +3.36% | -93.42% | 15879.995 → 910.353 | -94.20% | 9/0 | +3.36% | -93.48% |
| changed_overlap64 | 23160.419 → 1028.974 | -95.64% | 9/0 | +1.31% | -94.76% | 23144.428 → 1031.217 | -95.63% | 9/0 | +1.28% | -94.74% |
| locked_sparse64 | 134.775 → 78.339 | -43.45% | 9/0 | +1.71% | -33.26% | 133.574 → 77.269 | -43.80% | 9/0 | +1.40% | -33.52% |

**Decisive failure:** all_locked_three CPU111.745→173.804 ns (+62.059 ns absolute, +57.30% paired); wall104.001→165.856 ns (+61.855 ns, +58.37% paired). Candidate slower than both controls all9/9 CPU and wall, A/A only2.58% CPU/1.69% wall. Same requested allocations. Extra preflight over locked IDs is plausible but cause not isolated by this measurement. This fails predeclared ordinary rule; not legitimate to disregard because absolute ns small. Empty +11.20% paired CPU and +11.21% wall with six losses, tiny timing floor; one route +1.60% CPU/+7.50% wall with five losses, not independently decisive but retained. Two route nearly flat. Three and two-unlocked three positive. No threshold tuning.

Large isolated gains remain evidence for the architectural idea, not readiness: sparse128 CPU17.022→0.404 ms (−97.62% paired); dense64 7.491→0.615 ms (−91.80%); dense64 updates19.083→0.897 ms (−95.32%); highwater64 15.895→0.921 ms (−94.15%); all nine pairs below both controls in these cases.

## Requested allocator results and query capacity
Separate Counting152 rows plus COMPLETE. All4 AB/BA numeric observations per arm identical, all after=baseline. Values absolute: baseline / held at sampled map or result / after / peak requested live bytes / allocation-reallocation requests / cumulative requested bytes / max HashMap insertion capacity (not physical buckets) / max sum Vec capacity slots. Max keys/entries/max_cell equal verified roster in all rows. Capacities sampled at completed query, peak actual instrumentation includes transient transitions; no PSS/RSS.

| Case | A all4 values | B all4 values |
|---|---:|---:|
| empty | 767 / 767 / 767 / 767 / 0 / 0 / 0 / 0 | 767 / 767 / 767 / 767 / 0 / 0 / 0 / 0 |
| one | 1217 / 1281 / 1217 / 1537 / 11 / 752 / 0 / 0 | 1217 / 1281 / 1217 / 1537 / 11 / 752 / 0 / 0 |
| two | 1669 / 2597 / 1669 / 2909 / 47 / 4152 / 14 / 32 | 1669 / 2597 / 1669 / 2909 / 47 / 4152 / 14 / 32 |
| three | 2123 / 3899 / 2123 / 4443 / 103 / 10500 / 28 / 64 | 2123 / 3899 / 2123 / 4443 / 79 / 5900 / 28 / 64 |
| all_locked_three | 2186 / 2378 / 2186 / 2378 / 4 / 192 / 0 / 0 | 2186 / 2378 / 2186 / 2378 / 4 / 192 / 0 / 0 |
| one_unlocked_three | 2188 / 3964 / 2188 / 4508 / 37 / 3628 / 28 / 64 | 2188 / 3964 / 2188 / 4508 / 37 / 3628 / 28 / 64 |
| two_unlocked_three | 2188 / 3964 / 2188 / 4508 / 70 / 7064 / 28 / 64 | 2188 / 3964 / 2188 / 4508 / 58 / 4764 / 28 / 64 |
| duplicate_locked_ids | 2646 / 4742 / 2646 / 5030 / 91 / 7832 / 28 / 96 | 2646 / 4742 / 2646 / 5030 / 69 / 5180 / 28 / 96 |
| duplicate_rc_loops | 2760 / 5016 / 2760 / 5424 / 210 / 20488 / 28 / 108 | 2760 / 5040 / 2760 / 5400 / 116 / 10996 / 28 / 108 |
| degenerate_diagonal | 2621 / 3813 / 2621 / 4069 / 110 / 8992 / 14 / 48 | 2621 / 3813 / 2621 / 4069 / 73 / 5628 / 14 / 48 |
| shared_endpoints | 6268 / 19468 / 6268 / 19980 / 3229 / 434448 / 112 / 1024 | 6268 / 19468 / 6268 / 19980 / 556 / 86012 / 112 / 1024 |
| sparse64 | 30352 / 84384 / 30352 / 99568 / 41537 / 5793536 / 896 / 2016 | 30352 / 84384 / 30352 / 99568 / 2036 / 166124 / 896 / 2016 |
| sparse128 | 60049 / 168353 / 60049 / 198385 / 165121 / 23123456 / 1792 / 4064 | 60049 / 168353 / 60049 / 198385 / 4085 / 333052 / 1792 / 4064 |
| sparse128_updates | 60057 / 168361 / 60057 / 198393 / 165121 / 23123456 / 1792 / 4064 | 60057 / 168361 / 60057 / 198393 / 4085 / 333052 / 1792 / 4064 |
| dense64 | 30351 / 71455 / 30351 / 71967 / 42049 / 8764160 / 112 / 4096 | 30351 / 71455 / 30351 / 71967 / 2296 / 422204 / 112 / 4096 |
| dense64_updates | 30359 / 433831 / 30359 / 557239 / 167188 / 25338160 / 7168 / 16128 | 30359 / 464551 / 30359 / 585911 / 6334 / 1083548 / 7168 / 19968 |
| highwater64 | 30355 / 433827 / 30355 / 555187 / 146841 / 21186688 / 7168 / 16128 | 30355 / 433827 / 30355 / 555187 / 5888 / 963612 / 7168 / 16128 |
| changed_overlap64 | 30361 / 433833 / 30361 / 555193 / 214481 / 31129600 / 7168 / 16128 | 30361 / 433833 / 30361 / 555193 / 8000 / 1057820 / 7168 / 16128 |
| locked_sparse64 | 31527 / 85559 / 31527 / 100743 / 1361 / 185016 / 896 / 2016 | 31527 / 85559 / 31527 / 100743 / 734 / 95692 / 896 / 2016 |

**Second blocker:** dense64_updates peak557,239→585,911 B (+28,672 B, +5.15%); held433,831→464,551 B (+30,720 B), max per-cell Vec slots16,128→19,968 (+3,840), every one of four pairs. Exact map content unchanged (max entries4,032), capacity retention accounts for the extra slots, not difference in geometry. Strong CPU/request savings do not offset this frozen high-water gate. Other highwater64/changed_overlap peak unchanged555,187/555,193 B, respectively. Sparse128 peak198,385 unchanged; requests165,121→4,085, cumulative23,123,456→333,052 B. Sparse64 requests41,537→2,036. Dense64 updates requests167,188→6,334, cumulative25,338,160→1,083,548 B. Duplicate-loop held+24 B, peak−24 B, not decisive. No OS anonymous-memory or app memory claim.

## Exact provenance
Runner18,673 B SHA-256 `43c3164581a8cce0bfd813ae7462116547f4caea034d18a813e906fe8366729e`; separate System and Counting, explicit CPU5, private empty env/cwd, bounded child process clock/supervision, stage295s and child15s deadline. Both modes actual exit0, stderr zero:
- Timing513+COMPLETE SHA-256 `49953a0e20a21b31a46abc57844953126c6e797b4edf2a799eafeffc6e61bae0`.
- Counting152+COMPLETE SHA-256 `55783c4f5abf00643751a0164d683c8ba4df1a5b098a651ec453958325270616`.
All665 data records independently verified exact source-derived metadata, query witnesses/sums, order/schema, capacity bounds/max content, after-drop equality, actual ELF hashes/COMPLETE CPU. Fourteen frozen source/build/ELF identities:
- `target/release/phase-timing`: `64213ec4c08f1753c19f54b08cd01e202c8cc250930281fcbc586462a147d36f`
- `target/release/phase-counting`: `f647fb225c1e7ebf34fd0e99201f38898215c545ddd3efd2ba92b3b0b55d4a6f`
- `build-argv.txt`: `88d801a69fedc3ff1caff79b13210c314dc9a27f0ff448651a059ab57893562f`
- `build.stderr`: `8930e00dda0c4e5ca01ebe274a5403e9e0dc01676beea98521df3f1c8c3d4cc5`
- `build.stdout`: `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`
- `project/Cargo.lock`: `b7547587060507dca89c3ca619d25dde58bc18c0c7c66c5dcc8f3ed9cb8d1872`
- `project/Cargo.toml`: `3e4a69dd92c5999ca1808ccd648b702264a170e3698b5d18725804e2a1d96271`
- `project/src/common.rs`: `5204035a43fa39b08d19019aa67d13345eb6bdec50f49f4fe4af643ac185fec0`
- `project/src/timing.rs`: `63d3f0e0517f09c3dc94efca17c029e3840613c62a5cec5ffdd52490959be591`
- `project/src/counting.rs`: `eddb6239d66781cc5e0b062becbc83863fd246f29fc13eea5ca175884819bb7a`
- `project/src/core/geometry.rs`: `2b9ada1f742c02d063042debc66ea7ff8930cbaf05ef8e80cad08d7de408f3c2`
- `project/src/core/mod.rs`: `f2f0fd74757dd02f022e80b4009c1bb1ce5bc49f1a7d717a7a67ed4172a64aba`
- `project/src/flowchart/mod.rs`: `97d44f2fb0ef7fb79cc8f7c04438d34bc262a99774abb427cd310bceb56c7107`
- `project/src/flowchart/types.rs`: `b976ed88abeeecf0c95429f5848a34002015329b59e9f7bf0ab8701f00314b9f`

## Future direction, not a revision
Do not publish this candidate as ready or rerun/tune the gate. A separately justified architecture hypothesis could derive reuse while traversing the already-required reverse unlocked iteration, avoiding a distinct all-locked preflight, without changing locked route semantics or introducing threshold tuning. The retained capacities need separate invariant-based design: if an actual cell's occupant count contracts, a new storage representation/lifetime could avoid excess reserved slots, but arbitrary shrinking thresholds or repeated reallocations would defeat the purpose. Prove exact ordered multiplicity, route-index identity and all geometry queries; then source peer and fresh measured ordinary/high-water gates. No patch revision yet.

Full native route/canvas test remains HOLD (exact pinned dev graph missing syn3.0.9, no substitute). [DOT #3267](https://github.com/Qweasd123tg/proteus-modules-dot/pull/3267) native capture gate applies to future viable candidate. Actual phase does not solve routes or render; no whole-product acceleration, PSS or FPS claim. Preserve this negative report as research, not accepted patch.
