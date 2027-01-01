# TUI Mermaid: filtered route-edge owner without deep Diagram clone

**Status:** source and isolated release phase GO; native TUI/whole application HOLD. Independent candidate, no accepted number. No claim of full rendering, GPU/FPS, OS memory or app acceleration.

## Baseline and source scope
Repository `Proteus-harness/Proteus-tui` base `27ce6da4fce8441bf6b4a56fea8926b9773da2f7`; AGENTS at `packages/cli-rs/AGENTS.md` blob `e70a46b3e8907b472a6594868efb447192146d12`. Only product file `packages/cli-rs/crates/mermaid/src/flowchart/routing.rs`, before blob `53b40185aa294439cb144787f781fd83769e3791`. Exact independent patch 4720 bytes, SHA-256 `43c9c30919ed7f288a35a07df82e15f09ea954e5d04d8a44b08b392ec6a00016`, nine hunks. Strict exact baseline forward/reverse checked; #3265 count-only routing hunks are disjoint and exact combined forward/reverse checked. #3267 text projection changes text.rs; #3269 member-routing preparation changes layout.rs. No prerequisite and no additive claim with any earlier patch.

The original `route_edges` constructs a filtered Diagram using the same filtered Vec<Rc<Edge>> plus `..diagram.clone()`. Its cloned nodes and direction are never read, and its cloned subgroup data is value-equal to the original. Candidate keeps exactly the existing filtered Rc vector and its owner lifetime, but borrows original subgroup data. Parallel helper takes filtered edge slice; two subgroup helpers take original immutable Diagram plus filtered slice. ObstacleContext references original, whose subgroup read is its sole Diagram field access. Direction closures, all route ordering, handled/locked IDs, groups, actual endpoint geometry, overlap logic, edge metadata, filtering predicate and order unchanged. No added any() scan or branch for all-rendered edges, no mutation, no limits or security/runtime/API changes.

Source call audit: all 32 Mermaid Rust production files and 4 native test modules, sole public call at layout.rs closure line 104; ordinary route line 118; member routes 121, 124, 127, 132; full endpoint plus locked routes 158, 169. Original Layout-owned first clone and #3269 outer preparation retained outside this phase. Horizontal fallback may run second direction. Parallel helper only call 1267; subgroup exit/entries 1282/1283; horizontal_subgraph only calls 541/559/598 and only reads subgroups line319. ObstacleContext declared816, constructed1309, read by obstacle/label routines, only Diagram access context.diagram.subgraphs line826. Group-label closure already uses original subgroups and unchanged filtered edge slice. Actual NodeBounds/Frames are separate inputs, not cloned Diagram.nodes. No production flowchart pointer/strong-count observations.

Source identities:
- `flowchart/layout.rs`: `0ddab484b6060e49f4ef6293f8f8124a40bad316`
- `flowchart/types.rs`: `ae367ffb17ec22388aae7331a4bdff52ef3c02d918`
- native `limits.rs`: `9ac73380d9eb1a985999c53cc81235259c0717c7`
- native `main.rs`: `ed69b095b904f9cf972f638de86c96632c1c100a`
- native `markdown.rs`: `dfc34a18682286e04a02a2ef1c7346fb005b5d00`
- native `oracle.rs`: `ec9baa1d187542d0a462885a5885de1f9bfafac4`
- Exact actual type extraction: 1,891 bytes, SHA-256 `5585afa6a95ee57041258cf548279a8c9445d78ddb988e2e0d96a832775f068b`.

## Isolated fixture and compiler evidence
Uses genuine source types: Diagram, Node, Edge, Subgraph, FlowDirection and enums, Vec/String/Rc; std-only package, actual old and new preparation expressions. A passes filtered edge and cloned subgroup slices; B passes same filtered edge vector and borrowed original subgroup slice. Sink only observes these slices, not cloned unused nodes/direction. First Layout owners prepared outside phase as baseline, including responsive direction owners. Reroute64 three distinct preprepared input values is a synthetic stress, not actual rerouting geometry. No measured #3269 outer clone removal or additivity. The 64-node chain with short labels is plausible; 256, long label, deep nesting, duplicate Rc and unknown endpoint controls are typed phase stress, not verified stock render admission.

Disassembly of actual timing ELF: new measured `new_prepare` at 0x18f50 calls filtered Vec from_iter at 0x18f71→0x203b0; old measured `old_prepare` at 0x191b0 calls the very same implementation at 0x191d8→0x203b0. A additionally calls Node Vec clone at 0x191ea→0x20ff0 and Subgraph Vec clone at 0x192b4→0x211b0, then observe at 0x19380 and Diagram drop glue at 0x1938d. B calls observe at 0x18f8e without those clone calls; only filtered-vector cleanup remains. Thus old redundant work is not eliminated by optimizing compiler in this actual isolated ELF. Addresses are not native application disassembly. Separate Counting confirms requested allocation elimination while retaining selected Vec costs.

Ten actual identities checked pre/post:
- `target/release/phase-timing`: `e4517836407c93f45954c21081b9fc86626f746928d0e869961fc01071f3c03f`
- `target/release/phase-counting`: `5cc89b4097800b97955a14f200e9cd1fa8e1056cf15626d3abcfb9767ec55196`
- `build-argv.txt`: `3127a87b640623d7b1a1998683106af375ed103d3f027b8c4e8a3792a339ecc4`
- `build.stderr`: `35ddaa0fe68be4b75634ea47396a1bd02385668e2e2a5adac185456f034e6014`
- `build.stdout`: `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`
- `project/Cargo.lock`: `9435fa3963e315fd8dc6b67d163e206ba9750cf4428454660df09b3fcbb5280c`
- `project/Cargo.toml`: `a3d21ab0473deb2b4eb0b1193c3adc19e2eb5c6ac5e6e49021b45ad09ec2ce85`
- `project/src/common.rs`: `d0fa2ac66b8ab12183822d80a0dfe3d8341a27e787adea6df3aa814509d7da58`
- `project/src/counting.rs`: `9565af08e9e76664c1bf80a99a4c5c7368e9b3660acfa6603ca9a0724c026fc6`
- `project/src/timing.rs`: `d2afa4d779b10ab549298f64f56962f0e6c6c40fab392105ca4c11efcd1c77f1`

Both bounded verify runs exit zero, 25 lines, 1,024 bytes each, identical SHA-256 `5683a82220825940ca4d846edb9984ede0e3096efe5aaeffcf6dad0b631d7d53`, stderr zero. Actual checks full selected Edge values incl id/from/to/label/style/arrows/order_only, exact Rc pointer and order, full subgroup values (id/label/node IDs/parent/direction) and expected borrowed/clone pointer for nonempty groups, original Rc strong counts after each arm drops, source/first Layout ownership unchanged. Exact source-derived roster:
```
VERIFIED empty 0 0 0 1 0 100000
VERIFIED ordinary2 2 1 0 1 1 20000
VERIFIED direct64 64 63 0 1 63 600
VERIFIED direct256 256 255 0 1 255 180
VERIFIED direct256_long 256 255 0 1 255 60
VERIFIED duplicate_rc 4 5 0 1 5 10000
VERIFIED no_group_unknown 2 2 0 1 2 10000
VERIFIED group_small_direct 4 3 1 1 4 10000
VERIFIED group64_direct 64 63 1 1 64 600
VERIFIED nested_duplicate_groups 8 7 3 1 10 5000
VERIFIED group_source_endpoint 4 4 1 1 5 8000
VERIFIED group_target_endpoint 4 4 1 1 5 8000
VERIFIED group_mixed_order_only 4 7 1 1 6 8000
VERIFIED group_order_only_only 4 5 1 1 4 8000
VERIFIED group256_trigger 256 256 1 1 257 180
VERIFIED responsive_lr 64 63 0 2 126 300
VERIFIED responsive_rl 64 63 0 2 126 300
VERIFIED nodes_no_edges 256 0 0 1 0 180
VERIFIED all_order_small 4 3 0 1 0 10000
VERIFIED all_order64 64 63 0 1 0 600
VERIFIED mixed64 64 63 0 1 31 600
VERIFIED late_order64 64 63 0 1 62 600
VERIFIED deep_groups64 64 65 8 1 72 600
VERIFIED deep_groups256 256 257 16 1 272 180
VERIFIED reroute64 64 65 1 3 195 200
```

Runner exact 17,846 bytes SHA-256 `8430b448f2137f353a949fdb30e0a74ce0cd03489dfbf7f7e49c16fb44cc836f`: same hardened runner mechanics as independent member-owner phase, separate System timing and Counting links. Explicit CPU 5, empty env/private cwd, actual child clock, bounded stage and own-child cleanup, pre/post exact hashes. Actual timing675 + COMPLETE, SHA-256 `24650e93aab00389092c2e317e0455f0e54b7a0e08c5c803734d940353d53a90`; counting200 + COMPLETE, SHA-256 `893fe8037bfc778617786f8c13e98d59924d96f4a003120c75ffaab365b72a37`. Both exits zero, empty stderr. Independently checked all 875 data records exact schema/order/roster, values, result sums, roles/trial position, frozen COMPLETE hash/CPU and final counts.

## Timing
Nine balanced independent A0/A1/B triples each case. Times in ns per prepared batch (responsive 2, reroute3, other1). A median of within-trial mean A0/A1; B median B. Paired Δ median of B/mean(A0,A1)−1, not ratio of separate medians. A/A median absolute spread; wins/losses B below both/above both A. Worst largest paired percentage; even worst of every case remains favorable. CPU includes host synchronization READY/START/DONE floor; Rust wall measures loop. Near-zero B in all-order/no-edge/empty especially dominated by floor; ratios are not whole-product acceleration.

| Case | CPU A → B ns | CPU paired Δ | CPU wins/losses | CPU A/A | CPU worst | Wall A → B ns | Wall paired Δ | Wall wins/losses | Wall A/A | Wall worst |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| empty | 25.364 → 7.597 | -70.14% | 9/0 | +13.49% | -45.78% | 25.179 → 7.464 | -70.78% | 9/0 | +13.62% | -46.20% |
| ordinary2 | 140.023 → 19.905 | -85.77% | 9/0 | +20.22% | -73.61% | 140.711 → 19.241 | -86.33% | 9/0 | +19.12% | -74.26% |
| direct64 | 5235.749 → 337.660 | -93.83% | 9/0 | +7.12% | -86.81% | 5198.797 → 317.473 | -94.34% | 9/0 | +8.05% | -89.80% |
| direct256 | 20580.428 → 792.756 | -95.96% | 9/0 | +7.93% | -93.81% | 20448.086 → 699.189 | -96.43% | 9/0 | +8.99% | -94.12% |
| direct256_long | 63766.967 → 1043.150 | -98.15% | 9/0 | +14.34% | -94.30% | 63322.842 → 715.650 | -98.75% | 9/0 | +15.04% | -95.63% |
| duplicate_rc | 281.797 → 62.936 | -79.08% | 9/0 | +12.77% | -55.45% | 278.142 → 60.942 | -79.75% | 9/0 | +13.46% | -56.56% |
| no_group_unknown | 127.868 → 21.356 | -82.53% | 9/0 | +6.29% | -75.95% | 126.605 → 20.349 | -83.55% | 9/0 | +5.93% | -76.69% |
| group_small_direct | 346.648 → 25.101 | -92.29% | 9/0 | +12.49% | -90.11% | 344.855 → 23.846 | -92.69% | 9/0 | +14.22% | -90.47% |
| group64_direct | 7141.576 → 353.167 | -95.66% | 9/0 | +14.13% | -89.34% | 7104.525 → 323.935 | -95.96% | 9/0 | +14.18% | -89.82% |
| nested_duplicate_groups | 921.807 → 82.387 | -92.08% | 9/0 | +10.91% | -85.12% | 910.230 → 79.418 | -92.33% | 9/0 | +10.29% | -85.45% |
| group_source_endpoint | 359.412 → 28.293 | -91.70% | 9/0 | +18.61% | -74.32% | 356.267 → 26.875 | -92.07% | 9/0 | +13.56% | -74.33% |
| group_target_endpoint | 363.626 → 27.874 | -92.47% | 9/0 | +12.13% | -81.90% | 363.356 → 23.566 | -93.18% | 9/0 | +12.35% | -90.18% |
| group_mixed_order_only | 461.355 → 69.248 | -84.45% | 9/0 | +5.21% | -69.05% | 454.262 → 67.438 | -84.82% | 9/0 | +5.64% | -69.42% |
| group_order_only_only | 379.060 → 25.741 | -92.78% | 9/0 | +19.65% | -88.08% | 379.647 → 24.396 | -93.26% | 9/0 | +19.87% | -88.55% |
| group256_trigger | 26874.256 → 882.556 | -96.83% | 9/0 | +12.83% | -94.37% | 26866.658 → 793.589 | -97.09% | 9/0 | +12.40% | -94.71% |
| responsive_lr | 12000.813 → 594.400 | -95.11% | 9/0 | +14.21% | -87.69% | 11664.635 → 547.390 | -95.34% | 9/0 | +14.30% | -88.01% |
| responsive_rl | 10693.693 → 587.823 | -94.48% | 9/0 | +5.28% | -87.26% | 10622.027 → 543.397 | -94.88% | 9/0 | +5.24% | -87.67% |
| nodes_no_edges | 19979.853 → 119.528 | -99.39% | 9/0 | +11.46% | -97.41% | 19890.017 → 8.389 | -99.96% | 9/0 | +11.98% | -99.89% |
| all_order_small | 216.145 → 9.315 | -95.44% | 9/0 | +7.72% | -93.55% | 216.942 → 8.201 | -95.98% | 9/0 | +7.66% | -94.20% |
| all_order64 | 5030.583 → 55.472 | -98.90% | 9/0 | +15.97% | -98.28% | 4998.279 → 34.937 | -99.30% | 9/0 | +16.84% | -98.74% |
| mixed64 | 5426.333 → 222.598 | -95.71% | 9/0 | +12.57% | -91.06% | 5425.901 → 199.750 | -96.09% | 9/0 | +12.64% | -93.79% |
| late_order64 | 5857.361 → 306.492 | -94.54% | 9/0 | +5.24% | -88.39% | 5799.637 → 284.000 | -95.19% | 9/0 | +6.50% | -88.87% |
| deep_groups64 | 24479.361 → 312.913 | -98.72% | 9/0 | +8.25% | -96.31% | 24470.651 → 287.458 | -98.84% | 9/0 | +8.49% | -96.93% |
| deep_groups256 | 170214.569 → 1140.711 | -99.44% | 9/0 | +8.18% | -94.03% | 169887.375 → 938.467 | -99.55% | 9/0 | +8.25% | -94.23% |
| reroute64 | 20013.768 → 1025.855 | -94.60% | 9/0 | +12.90% | -89.21% | 19972.112 → 954.795 | -94.96% | 9/0 | +12.36% | -89.47% |

All 25 cases have 9/9 CPU and measured wall B below both controls, including 14 marked ordinary (empty, small, subgroup endpoints, all-order, mixed, late-order) and separate deep/reroute stresses. No material ordinary adverse under frozen threshold (>5% and B above both controls all nine, corroborated CPU/wall). Median A/A CPU spread 5.21–20.22%; worst paired CPU change −45.78% (empty), all nonempty CPU paired medians −79.08% or better. No native/renderer claim.

## Allocation
All four independent balanced AB/BA pairs per case match exact absolute numeric values within each arm. Baseline and after drop equal on all 200 observations; A/B baseline also matches. Columns are requested live bytes at baseline/held(at actual sink)/after/peak, then number of allocation/reallocation requests and cumulative requested bytes. These are fixture requested bytes, not PSS/RSS/anonymous pages. Retained selected vector costs remain as real requests. Peak can exceed held due to temporary old overwritten edge clone; no assumptions about real allocator page reclamation.

| Case | A pairs 1–4 identical: baseline/held/after/peak/requests/bytes | B pairs 1–4 identical: baseline/held/after/peak/requests/bytes |
|---|---:|---:|
| empty | 848 / 848 / 848 / 848 / 0 / 0 | 848 / 848 / 848 / 848 / 0 / 0 |
| ordinary2 | 1340 / 1536 / 1340 / 1544 / 7 / 204 | 1340 / 1372 / 1340 / 1372 / 1 / 32 |
| direct64 | 24199 / 31879 / 24199 / 32383 / 135 / 8664 | 24199 / 24711 / 24199 / 24711 / 5 / 992 |
| direct256 | 94664 / 125384 / 94664 / 127424 / 521 / 34776 | 94664 / 96712 / 94664 / 96712 / 7 / 4064 |
| direct256_long | 586189 / 862669 / 586189 / 864709 / 521 / 280536 | 586189 / 588237 / 586189 / 588237 / 7 / 4064 |
| duplicate_rc | 2135 / 2527 / 2135 / 2567 / 12 / 464 | 2135 / 2199 / 2135 / 2199 / 2 / 96 |
| no_group_unknown | 1505 / 1701 / 1505 / 1717 / 7 / 212 | 1505 / 1537 / 1505 / 1537 / 1 / 32 |
| group_small_direct | 2634 / 3164 / 2634 / 3188 / 17 / 554 | 2634 / 2666 / 2634 / 2666 / 1 / 32 |
| group64_direct | 26602 / 35322 / 26602 / 35826 / 171 / 9704 | 26602 / 27114 / 26602 / 27114 / 5 / 992 |
| nested_duplicate_groups | 4659 / 6036 / 4659 / 6092 / 39 / 1465 | 4659 / 4723 / 4659 / 4723 / 2 / 96 |
| group_source_endpoint | 2789 / 3319 / 2789 / 3351 / 17 / 562 | 2789 / 2821 / 2789 / 2821 / 1 / 32 |
| group_target_endpoint | 2789 / 3319 / 2789 / 3351 / 17 / 562 | 2789 / 2821 / 2789 / 2821 / 1 / 32 |
| group_mixed_order_only | 3106 / 3668 / 3106 / 3724 / 18 / 650 | 3106 / 3170 / 3106 / 3170 / 2 / 96 |
| group_order_only_only | 2921 / 3451 / 2921 / 3491 / 17 / 570 | 2921 / 2953 / 2921 / 2953 / 1 / 32 |
| group256_trigger | 104804 / 139348 / 104804 / 141396 / 653 / 38608 | 104804 / 106852 / 104804 / 106852 / 7 / 4064 |
| responsive_lr | 31956 / 39636 / 31956 / 40140 / 270 / 17328 | 31956 / 32468 / 31956 / 32468 / 10 / 1984 |
| responsive_rl | 31956 / 39636 / 31956 / 40140 / 270 / 17328 | 31956 / 32468 / 31956 / 32468 / 10 / 1984 |
| nodes_no_edges | 61009 / 89681 / 61009 / 89681 / 513 / 28672 | 61009 / 61009 / 61009 / 61009 / 0 / 0 |
| all_order_small | 1974 / 2302 / 1974 / 2326 / 10 / 352 | 1974 / 1974 / 1974 / 1974 / 0 / 0 |
| all_order64 | 24202 / 31370 / 24202 / 31874 / 130 / 7672 | 24202 / 24202 / 24202 / 24202 / 0 / 0 |
| mixed64 | 24198 / 31622 / 24198 / 32126 / 134 / 8152 | 24198 / 24454 / 24198 / 24454 / 4 / 480 |
| late_order64 | 24203 / 31883 / 24203 / 32387 / 135 / 8664 | 24203 / 24715 / 24203 / 24715 / 5 / 992 |
| deep_groups64 | 53338 / 75191 / 53338 / 75711 / 623 / 22853 | 53338 / 53850 / 53338 / 53850 / 5 / 992 |
| deep_groups256 | 324467 / 468912 / 324467 / 470968 / 4441 / 148517 | 324467 / 326515 / 324467 / 326515 / 7 / 4064 |
| reroute64 | 44977 / 53697 / 44977 / 54217 / 513 / 29160 | 44977 / 45489 / 44977 / 45489 / 15 / 2976 |

Direct256 extra requested peak 32,760→2,048 B (−30,712); requests 521→7, cumulative 34,776→4,064 B. Long256 extra peak 278,520→2,048 B (−276,472). Deep256 146,501→2,048 B (−144,453); requests 4,441→7, cumulative 148,517→4,064 B. Group256 endpoint extra peak 36,592→2,048 B; requests653→7. Reroute64 extra peak9,240→512 B; cumulative29,160→2,976 B, requests513→15. All-order64 extra peak7,672→0 B,130→0 requests; no edges256 extra peak28,672→0 B. All-order/small/mixed/late control behavior unchanged and no faster filter substituted. No limits, quality, caches or history change. This is strictly isolated prep, distinct from #3269 member preparation and not to be added without actual combined native capture.

## Native gate and risks
Native TUI exact graph unavailable on stand; unchanged lock 46fdecb3d006924ea0fcb45959d1f5a05b46bff5, missing exact syn 3.0.9 previously documented. No substitute or dependency pin change. [DOT #3267](https://github.com/Qweasd123tg/proteus-modules-dot/pull/3267) captures the native validation gate. Require baseline vs candidate full Mermaid crate tests, native oracle/Markdown/limits A/B even where baseline differs from TS reference, rendered cells/styles, routes/label ordering and geometry, subgroup entry/exit/owner obstacles, order-only layout edges, locked mixed-group routes and responsive LR→TD/RL→BT. Confirm real renderer/full app behavior separately; source and fixture do not execute route_edges itself, geometry or drawing. Preserve independent DOT patch and exact baseline, no accepted number.
