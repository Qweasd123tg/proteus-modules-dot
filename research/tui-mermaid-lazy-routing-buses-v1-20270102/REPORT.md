# TUI Mermaid: lazy immutable routing extrema

**Isolated release phase GO under frozen gate for repeated CPU and allocator churn. Native route solver/canvas HOLD.** No accepted number, no requested peak reduction in any case, and ordinary small-case directional overhead disclosed.

## Source, scope and exact composition
Repo `Proteus-harness/Proteus-tui` base `27ce6da4fce8441bf6b4a56fea8926b9773da2f7`; AGENTS blob `e70a46b3e8907b472a6594868efb447192146d12`. One product file `packages/cli-rs/crates/mermaid/src/flowchart/routing.rs`, before blob `53b40185aa294439cb144787f781fd83769e3791`. Standalone independent diff 2683 B SHA-256 `1f6b996f0563371ddfb6d591cc9adedf8c282a78e347ff53f424a1c1dbf575eb`; cumulative diff 2665 B SHA-256 `6f00503a1c910df0593e77328531316161d69b3d2f5ca0e5240047585816fb39` after #3265 count, #3270 inner route owner and #3271 label point. Strict forward/reverse on exact standalone and cumulative inputs. #3272 occupancy sweep is report-only HOLD and **not** a dependency. #3267 text and #3269 outer member independently disjoint. No additive performance claim.

In private avoid_node_obstacles, after existing clear/invalid endpoint checks, each eligible reroute computes same routing Bounds Vec (ordered immutable nodes then immutable frames) and four min/max extrema with BUS_CLEARANCE. New private invocation-local OnceCell<(i32,i32,i32,i32)> in existing ObstacleContext lazily computes exact original expression once. Original arithmetic/order/sentinels, collision guard/locked skip, all per-route owner/other label extensions, sorted_unique, floating candidate cap, routing geometry and outputs unchanged. Context maps immutable for one route_edges call; new call after frame changes creates fresh context. No global cache or heap-retained data, no initialization on locked/clear/invalid endpoint, safe Rust. Original Vec lexical lifetime through rest of old function; in new closure it drops before tuple use. Actual held reduction at isolated observer may reflect lexical drop order rather than OS memory; peak unchanged.

## Actual isolated evidence
Complete actual baseline geometry/types modules, std-only package, exact original/new extrema and BUS_CLEARANCE3. Prepared ordered actual NodeBounds/SubgraphBounds refs, preprovided locked/clear/invalid/eligible event sequence; **actual collision predicate, endpoint resolution, solver and canvas are not measured**. One cache per invocation, reset in fresh contexts, exact tuple and compute count parity with independent direct min/max oracle and weighted witness. No artificial Vec observation, generic no-op measurement hooks.

Actual Timing ELF measured `old_batch` 0x18580 branches on eligible event at 0x185d0 then calls Vec<Bounds>::from_iter at 0x18619→0x1e670. Measured `new_batch` 0x17e20 tests eligible at 0x17e90, OnceCell tag at 0x17ea0, first initialization call at 0x17ef8→0x1d340, which calls common Vec collect at 0x1d385→0x1e670; cached path skips collection. This is isolated source-derived ELF only, not native app disassembly. Counting confirms old requests retained and repeated work removed.

Both bounded verify exit0, 18 exact rows, 871 B each identical SHA-256 `88da7bebb99d9d611af1142cd54453f99e5feea1aafcd7b1fdb04b6bd7bc9843`, stderr zero. Independently compared exact source-derived weighted tuple witness and eligible old/new computation counts, actual per-event full tuple parity inside verifier. Default empty eligible exercises extrema sentinels directly; **cannot represent a valid native endpoint**. Roster case/contexts/events/bounds/eligible/old_compute/new_compute/witness/reps:
```
VERIFIED empty 1 0 0 0 0 0 0 30000
VERIFIED all_locked 1 3 3 0 0 0 0 20000
VERIFIED clear 1 1 1 0 0 0 0 20000
VERIFIED invalid 1 1 1 0 0 0 0 20000
VERIFIED mixed_skipped 1 5 4 0 0 0 0 15000
VERIFIED one_node 1 1 1 1 1 1 34359738369 10000
VERIFIED one_frame 1 1 1 1 1 1 34359738376 10000
VERIFIED default_empty_eligible 1 1 0 1 1 1 34359738360 10000
VERIFIED one_combined_ties 1 1 4 1 1 1 34359738311 6000
VERIFIED late_first 1 8 20 1 1 1 34359738397 2000
VERIFIED repeat_small 1 5 5 3 3 1 103079214966 2000
VERIFIED repeat64 1 64 64 64 64 1 2199023282048 200
VERIFIED repeat128 1 128 128 128 128 1 4398046600960 80
VERIFIED repeat256 1 128 256 128 128 1 4398046686976 40
VERIFIED frames64 1 48 64 48 48 1 1649267471856 200
VERIFIED combined 1 64 192 64 64 1 2199023291392 80
VERIFIED reset 2 5 20 4 4 2 137438953324 1500
VERIFIED reset_skip 4 7 16 2 2 2 68719476630 1500
```

## Timing and ordinary controls
486 System rows plus COMPLETE; nine independent balanced A0/A1/B triples per case. Times **ns per prepared batch**; A median of within-trial means of A0/A1, B median B; paired Δ median B/mean(A0,A1)−1, not ratio of medians. W/L B below/above both controls. A/A median absolute spread; worst highest paired percentage. CPU includes READY/START/DONE synchronization overhead; Rust loop wall independently measured. Very short skipped/first-collision controls are near this host timing floor.

| Case | CPU A → B ns | CPU Δ | W/L | CPU A/A | CPU worst | Wall A → B ns | Wall Δ | Wall W/L | Wall A/A | Wall worst |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| empty | 4.058 → 3.972 | +2.75% | 0/5 | +9.36% | +24.32% | 3.682 → 3.603 | +0.72% | 0/5 | +10.37% | +27.08% |
| all_locked | 5.481 → 6.038 | +6.76% | 0/5 | +4.19% | +1008.87% | 4.842 → 5.526 | +7.30% | 1/6 | +1.63% | +1115.05% |
| clear | 5.096 → 5.132 | -9.60% | 2/2 | +14.72% | +7.48% | 4.460 → 4.514 | -8.54% | 3/2 | +16.02% | +10.13% |
| invalid | 5.964 → 4.945 | -16.21% | 2/2 | +39.45% | +62.01% | 5.245 → 4.348 | -15.99% | 1/2 | +40.48% | +66.56% |
| mixed_skipped | 6.656 → 7.736 | +12.03% | 0/6 | +3.46% | +53.16% | 5.814 → 6.708 | +14.42% | 0/6 | +4.31% | +60.38% |
| one_node | 26.095 → 27.222 | +5.76% | 2/5 | +10.48% | +454.10% | 25.144 → 25.910 | +6.99% | 2/6 | +11.61% | +472.27% |
| one_frame | 25.211 → 28.227 | +7.28% | 0/5 | +9.73% | +28.32% | 24.107 → 27.216 | +8.74% | 0/5 | +10.71% | +29.47% |
| default_empty_eligible | 10.943 → 14.164 | +26.32% | 0/7 | +4.33% | +192.09% | 9.907 → 13.016 | +30.74% | 0/7 | +1.71% | +209.11% |
| one_combined_ties | 36.005 → 40.347 | +7.16% | 1/5 | +8.99% | +520.15% | 34.268 → 38.281 | +7.77% | 0/5 | +8.25% | +546.52% |
| late_first | 80.733 → 72.609 | -8.55% | 7/2 | +11.37% | +47.34% | 75.503 → 66.631 | -10.36% | 7/2 | +9.01% | +53.47% |
| repeat_small | 110.673 → 46.108 | -53.97% | 8/1 | +13.37% | +22.51% | 105.371 → 41.253 | -56.55% | 7/2 | +12.61% | +22.52% |
| repeat64 | 12006.173 → 309.475 | -97.36% | 9/0 | +2.71% | -92.16% | 12108.090 → 253.415 | -97.86% | 9/0 | +2.80% | -95.86% |
| repeat128 | 46451.781 → 611.700 | -98.62% | 9/0 | +16.76% | -96.71% | 46415.688 → 483.350 | -98.95% | 9/0 | +13.57% | -97.18% |
| repeat256 | 109002.750 → 1075.300 | -98.99% | 9/0 | +11.27% | -98.31% | 108599.350 → 764.950 | -99.27% | 9/0 | +11.36% | -98.58% |
| frames64 | 9197.593 → 289.940 | -96.88% | 9/0 | +8.37% | -95.52% | 9120.470 → 234.330 | -97.44% | 9/0 | +10.33% | -97.20% |
| combined | 42894.525 → 672.875 | -98.28% | 9/0 | +41.19% | -97.57% | 43001.363 → 539.125 | -98.69% | 9/0 | +40.46% | -98.28% |
| reset | 187.461 → 101.363 | -44.28% | 9/0 | +9.30% | -20.00% | 179.322 → 93.096 | -46.61% | 9/0 | +9.52% | -10.72% |
| reset_skip | 74.422 → 75.033 | +1.33% | 1/4 | +5.84% | +3.79% | 63.746 → 67.658 | +4.40% | 1/6 | +2.11% | +8.03% |

No ordinary/control case has all nine B above both A controls, so no stable material ordinary regression under frozen rule (>5% paired median, 9/9 slower than both, corroborated by both clocks). Several directional overheads are real measurements and not hidden: mixed_skipped CPU+12.03% (~1.08 ns) and wall+14.42%, six losses; all_locked +6.76%/~0.56 ns CPU, five losses, very large isolated noise outlier; one_node +5.76%, one_frame+7.28% (~3 ns), one_combined_ties+7.16% (~4.34 ns), each five CPU losses; default_empty_eligible +26.32%/~3.22 ns CPU and +30.74% wall, seven losses, synthetic invalid-native arithmetic case. Reset_skip CPU+1.33%/wall+4.40%. No universal acceleration claim. Late_first median improves but adverse outlier remains. Combined dense A/A spread41.19% CPU, all nine wins. Five repeated larger cases have 9/9 CPU and wall wins; reset two independent contexts also 9/9. Large ratios are extrema-only, not actual solver or app acceleration.

## Requested allocator results
Separate Counting144 rows plus COMPLETE, four balanced AB/BA pairs. All numeric observations identical per arm within each case, after drop=baseline all144. Each cell absolute requested live baseline/held at tuple use/after/peak/request count/cumulative requested bytes. Eligible0 exact zero requests and held=peak=baseline; no allocation/peak regression. **Peak identical in every case.** Lower held is measured at tuple use, not a persistent-state or OS memory claim.

| Case | A all4: baseline/held/after/peak/requests/bytes | B all4: baseline/held/after/peak/requests/bytes |
|---|---:|---:|
| empty | 906 / 906 / 906 / 906 / 0 / 0 | 906 / 906 / 906 / 906 / 0 / 0 |
| all_locked | 1160 / 1160 / 1160 / 1160 / 0 / 0 | 1160 / 1160 / 1160 / 1160 / 0 / 0 |
| clear | 989 / 989 / 989 / 989 / 0 / 0 | 989 / 989 / 989 / 989 / 0 / 0 |
| invalid | 991 / 991 / 991 / 991 / 0 / 0 | 991 / 991 / 991 / 991 / 0 / 0 |
| mixed_skipped | 1255 / 1255 / 1255 / 1255 / 0 / 0 | 1255 / 1255 / 1255 / 1255 / 0 / 0 |
| one_node | 992 / 1016 / 992 / 1016 / 1 / 24 | 992 / 992 / 992 / 1016 / 1 / 24 |
| one_frame | 1001 / 1025 / 1001 / 1025 / 1 / 24 | 1001 / 1001 / 1001 / 1025 / 1 / 24 |
| default_empty_eligible | 924 / 924 / 924 / 924 / 0 / 0 | 924 / 924 / 924 / 924 / 0 / 0 |
| one_combined_ties | 1263 / 1359 / 1263 / 1359 / 1 / 96 | 1263 / 1263 / 1263 / 1359 / 1 / 96 |
| late_first | 2627 / 3107 / 2627 / 3107 / 1 / 480 | 2627 / 2627 / 2627 / 3107 / 1 / 480 |
| repeat_small | 1344 / 1464 / 1344 / 1464 / 3 / 360 | 1344 / 1344 / 1344 / 1464 / 1 / 120 |
| repeat64 | 6545 / 8081 / 6545 / 8081 / 64 / 98304 | 6545 / 6545 / 6545 / 8081 / 1 / 1536 |
| repeat128 | 12242 / 15314 / 12242 / 15314 / 128 / 393216 | 12242 / 12242 / 12242 / 15314 / 1 / 3072 |
| repeat256 | 23506 / 29650 / 23506 / 29650 / 128 / 786432 | 23506 / 23506 / 23506 / 29650 / 1 / 6144 |
| frames64 | 7041 / 8577 / 7041 / 8577 / 48 / 73728 | 7041 / 7041 / 7041 / 8577 / 1 / 1536 |
| combined | 18261 / 22869 / 18261 / 22869 / 64 / 294912 | 18261 / 18261 / 18261 / 22869 / 1 / 4608 |
| reset | 2719 / 2959 / 2719 / 2959 / 4 / 960 | 2719 / 2719 / 2719 / 2959 / 2 / 480 |
| reset_skip | 2670 / 2790 / 2670 / 2790 / 2 / 192 | 2670 / 2670 / 2670 / 2790 / 2 / 192 |

Repeat128 CPU46.452→0.612 µs (−98.62% paired), requests128→1, cumulative393,216→3,072 B, held extra3,072→0, peak extra3,072 same. Repeat256 CPU109.003→1.075 µs (−98.99%), cumulative786,432→6,144 B, requests128→1, held6,144→0, peak6,144 unchanged. Repeat64 requests64→1, cumulative98,304→1,536 B. Frames64 48→1, 73,728→1,536 B. Combined64×192 bounds req64→1, cumulative294,912→4,608 B. Reset actual 4→2 requests (two fresh contexts), not cross-context retained. One eligible case same request/byte/peak in both, held lower due to local drop; direct eligible-empty no requests. No PSS/anonymous/RSS/FPS claim.

## Reproducibility and remaining native gate
Runner18,076 B SHA-256 `377715eb225b39c93fab14020bf864ad78a68b4959e50d70cc083e57a3169a1c`; distinct System and Counting ELFs, CPU5, private empty environment/cwd, bounded actual child clock and own-child cleanup, 295s stage/15s child deadline, pre/post exact hashes. Both exit0 stderr empty:
- Timing486+COMPLETE SHA-256 `982b764d96b838d0ed3bfa03016246bb1a45f04f8aa90a972b29e05eaf81a0a5`.
- Counting144+COMPLETE SHA-256 `10abc804c8c0b9ec90f53dc042a2aff164f5ba27bd04091769c5a8ca3eb5e20d`.
All630 data rows independently verified exact order, schema, source-derived metadata/witness/sums, CPU/ELF COMPLETE, expected skip zero allocations, after drop. Fourteen exact frozen artifacts:
- `target/release/phase-timing`: `cf94068a367463f01d8cb2143ae3cd401af91e887654bdc2b349165fee7e7a3a`
- `target/release/phase-counting`: `5502b5f5ceaf1e9bf89548b3cffbf410b936bee8f067b56103059e8f673d876d`
- `build-argv.txt`: `109a8ae8610186ccd139ff207114ea555d5874ecb94a2c7e6bfa25616855765e`
- `build.stderr`: `26f7ee53b1079cb528a6a2008c048415575c0c99ede84edb0a5f550f7fa719ee`
- `build.stdout`: `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`
- `project/Cargo.lock`: `130cfd2df3e9f6e15fb915f0e9225118f4420f8d4e5ea6a4437c1f7d65eac866`
- `project/Cargo.toml`: `dc3eef9cbd2d0f5f270c9924237332aaa5b3f6179ae2512049465702314985f5`
- `project/src/common.rs`: `44964654058299f3e8082ad83446090d9f54a4de0f3400c4b005e9e61f95ae1f`
- `project/src/timing.rs`: `63d3f0e0517f09c3dc94efca17c029e3840613c62a5cec5ffdd52490959be591`
- `project/src/counting.rs`: `dd0065eb2697a04a17175657784768e9cf22ba95d98132f96558836b5b88bae1`
- `project/src/core/geometry.rs`: `2b9ada1f742c02d063042debc66ea7ff8930cbaf05ef8e80cad08d7de408f3c2`
- `project/src/core/mod.rs`: `f2f0fd74757dd02f022e80b4009c1bb1ce5bc49f1a7d717a7a67ed4172a64aba`
- `project/src/flowchart/mod.rs`: `97d44f2fb0ef7fb79cc8f7c04438d34bc262a99774abb427cd310bceb56c7107`
- `project/src/flowchart/types.rs`: `b976ed88abeeecf0c95429f5848a34002015329b59e9f7bf0ab8701f00314b9f`

One exact std-only root package under locked offline release and one compile job. Native TUI full dev graph remains unavailable with exact syn3.0.9 previously missing; no version substitution. [DOT #3267](https://github.com/Qweasd123tg/proteus-modules-dot/pull/3267) native capture gate: compare exact baseline/candidate full route solver, route points and ordering, canvas cells/styles, locked/clear/invalid endpoint behavior, actual frame side/geometry changes and context reset between route_edges calls. Reproduce real eligible-collision counts before attributing native speed. No whole-render/collision-solver/native/app acceleration, FPS or OS peak claim. Independent patch only, no #3272 dependency.
