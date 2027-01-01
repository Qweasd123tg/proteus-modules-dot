# TUI Mermaid: avoid unneeded member-routing owner

**Status:** source and isolated release phase GO; full native TUI and whole application HOLD. No accepted number. This is an independent candidate, not an application speed-up measurement.

## Baseline and scope
Repository `Proteus-harness/Proteus-tui`, base `27ce6da4fce8441bf6b4a56fea8926b9773da2f7`. AGENTS at `packages/cli-rs/AGENTS.md` blob `e70a46b3e8907b472a6594868efb447192146d12`. One changed product file `packages/cli-rs/crates/mermaid/src/flowchart/layout.rs`, before blob `0ddab484b6060e49f4ef6293f8f8124a40bad316`. Exact independent patch 3516 bytes, SHA-256 `78169e10d17614de5e511d892644570ccfa9fb76d4eac6e7653d9e330412bad1`; two hunks, strict forward/reverse checked on exact baseline and after the #3265 count-only patch. #3267 plain text projection changes `core/text.rs` independently; no prerequisite or combined speed claim. Both are phase candidates, not evidence of full native validation.

The original layout always constructs a node-ID set, checks for subgroup endpoints and clones Diagram before checking whether subgroups exist. The route input when there are no subgroups is the original owned Diagram; the constructed member is unused. The candidate delays these operations until the subgroup branch. In that branch it retains the original endpoint-membership condition excluding order-only edges as triggers, and retains the exact original edge filter including order-only edges where endpoints are both nodes. For a subgroup without actual subgroup endpoints, borrow the original owned Diagram rather than a value-equivalent clone. The first source clone, direction override, Layout ownership, four member-route call inputs/order, later full route, locked routes, and route_edges inner filtering clone are unchanged. No API, limits, security, runtime or layout algorithm change.

Actual call path: Mermaid render prepare → flowchart draw → layout → layout_with_direction; a horizontal overflow may invoke a second directional layout. The first owned Diagram remains, including direction override. Nested subgraph rank layout unchanged. Source audit found no flowchart code that observes node allocation addresses or Rc reference counts. Exact edge Rc identity is verified in the fixture. Native route/canvas outputs remain unverified.

Source blobs:
- `flowchart/drawing.rs`: `a0d72ad89321aa3cd5000fcabe50a6f67124085a`
- `flowchart/routing.rs`: `53b40185aa294439cb144787f781fd83769e3791`
- `flowchart/parser.rs`: `a1aa6b42ec7e16d2533baf1c232cba7c6acea0d5`
- `flowchart/types.rs`: `ae367ffb17ec22388aae7331a4bdff52ef3c02d918`
- `render.rs`: `5ee90771f32d5e756664c31366d3b6d5ac0f3781`
- Type extraction: `flowchart/types.rs`, 1,891 bytes, SHA-256 `5585afa6a95ee57041258cf548279a8c9445d78ddb988e2e0d96a832775f068b`. The earlier 2,091-byte metadata was a transcription error; actual bytes/hash and compiled fixture were unchanged. Genuine FlowDirection, Shape, EdgeStyle, Node, Edge, Subgraph and Diagram types using String, Vec and Rc.

## Isolated test and actual compiler output
Only the exact route-input preparation branches are isolated with actual source types, standard-library-only Rust. Both arms retain the original first source clone(s) before the measured phase. The sink observes only selected route input, membership and a scalar witness; it does not force the unused old member to remain live. Full route_edges, geometry and rendering are excluded. Counting instrumentation is in its separately linked fixture only; product patch is safe Rust. No PSS, GPU, FPS, native or application claim.

Actual timing ELF disassembly: old measured `old_prepare` starts at 0x1aae0. Calls Node Vec clone at 0x1ae50/0x1ae9b and Subgraph Vec clone at 0x1af37/0x1b0ab precede the subgroup-length branches at 0x1b002/0x1b113. The old no-subgroup arm therefore does not eliminate the clone. New measured `new_prepare` starts 0x19dc0, tests subgroup length at 0x19dd4, branches at 0x19dd9 to 0x19eb7 and tail-jumps directly to observe at 0x19ed0. The no-subgroup path skips set construction, edge scan and clone. These are isolated ELF addresses, not native product disassembly. The allocator confirms that the old work remains on real phase execution.

Ten exact frozen identities, checked pre/post:
- `target/release/phase-timing`: `ee44228b0e2b390d434d3539aed25dbd868c4c6090d68d9f8199340288ddfdf2`
- `target/release/phase-counting`: `8b0a31d1b37fbfcbb74c398a1d601867f3b2613a49adb9342cc3529d096b1821`
- `build-argv.txt`: `901fda56bc466d77fd99eb735b8a99049260fabb97f6890ff05ea8d98678805b`
- `build.stderr`: `5313f89e433d84d73630c2d025fced0e29a4a10f1c5f140e2d66b5b46a2eadd9`
- `build.stdout`: `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`
- `project/Cargo.lock`: `69ab15ec4930bc370c80465cee8c9c73ab613980b70cece82e667dbc7843e24b`
- `project/Cargo.toml`: `de931e0bb48ae4a5aae19b5cbdaae6278c9765836edc4eefbf34815c1fffd661`
- `project/src/common.rs`: `af45aa60453b22c9033902db91dfa74f828b49e66aac399c4780f6c9a4cdda2b`
- `project/src/counting.rs`: `9565af08e9e76664c1bf80a99a4c5c7368e9b3660acfa6603ca9a0724c026fc6`
- `project/src/timing.rs`: `d2afa4d779b10ab549298f64f56962f0e6c6c40fab392105ca4c11efcd1c77f1`

Both independently linked verify runs: exit zero, all 17 source-derived rows byte-identical, 718 bytes each, SHA-256 `642e0d19b40939b8e182a85de2575ce254bff3de55cba28a0fe411ad0bb206a5`; zero stderr. Every case checks actual full node, subgroup and edge fields, selected member and filtered edge ordering, exact Rc pointer identity, original ownership after A/B drop, internal expected borrow/clone address, exact direction and scalar witness. Warm checks run both arms. Source-derived proof roster:
```
VERIFIED empty 0 0 0 1 0 100000
VERIFIED ordinary2 2 1 0 1 3 20000
VERIFIED direct64 64 63 0 1 127 600
VERIFIED direct256 256 255 0 1 511 180
VERIFIED direct256_long 256 255 0 1 511 60
VERIFIED duplicate_rc 4 5 0 1 9 10000
VERIFIED no_group_unknown 2 2 0 1 4 10000
VERIFIED group_small_direct 4 3 1 1 12 10000
VERIFIED group64_direct 64 63 1 1 192 600
VERIFIED nested_duplicate_groups 8 7 3 1 26 5000
VERIFIED group_source_endpoint 4 4 1 1 13 8000
VERIFIED group_target_endpoint 4 4 1 1 13 8000
VERIFIED group_mixed_order_only 4 7 1 1 15 8000
VERIFIED group_order_only_only 4 5 1 1 14 8000
VERIFIED group256_trigger 256 256 1 1 769 180
VERIFIED responsive_lr 64 63 0 2 254 300
VERIFIED responsive_rl 64 63 0 2 254 300
```

Exact runner: 17,110 bytes, SHA-256 `e57f876299d25def906145c76f7314b1b7cf93073073e6d51a7a0cacbcbf4b52`. Separate System timing and Counting runs with fixed CPU 5, fresh private empty cwd and empty child environment, Linux child CPU clock, 295-second stage deadline, 15-second child deadline, exact input identities and only own-child cleanup. All 595 data records independently checked for exact order, schema, values, pairing, and matching COMPLETE ELF digest. Both exits zero and stderr empty:
- Timing 459 rows + COMPLETE; SHA-256 `bae95d601040e69e0f03d3f80b303cc5be33005eb36c95c14da20caec0dc7c92`.
- Counting 136 rows + COMPLETE; SHA-256 `e9d67b5090a74405761862f1d34971490850a01b63c24de1e4fa9516b104cdf4`.

## Timing results
Nine balanced independent processes each for A0, A1 and B per case. Times in ns per prepared batch, including 2 sequential layouts only for responsive cases. A is median per-trial arithmetic mean of A0/A1; B median B. Paired percentage is median of each B / mean(A0,A1) - 1, not quotient of separate medians. A/A is median absolute paired percentage spread. Win/loss counts B below both/above both A controls. Worst is largest paired percentage (adverse outliers retained). CPU clock includes READY/START/DONE host synchronization overhead; Rust wall directly times repetitions. B in narrow no-subgroup cases falls near host timing floor, so do **not** interpret the huge nominal ratio as product acceleration.

| Case | CPU A → B ns | CPU paired Δ | CPU wins/losses | CPU A/A | CPU worst | Wall A → B ns | Wall paired Δ | Wall wins/losses | Wall A/A | Wall worst |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| empty | 21.565 → 4.916 | -77.37% | 9/0 | +4.85% | -71.44% | 21.577 → 4.743 | -77.65% | 9/0 | +4.87% | -71.91% |
| ordinary2 | 224.517 → 5.963 | -97.27% | 9/0 | +4.91% | -94.47% | 223.775 → 4.364 | -97.92% | 9/0 | +4.73% | -95.38% |
| direct64 | 8122.972 → 26.447 | -99.65% | 9/0 | +5.55% | -99.17% | 8093.311 → 4.658 | -99.94% | 9/0 | +6.59% | -99.94% |
| direct256 | 33444.331 → 62.461 | -99.81% | 9/0 | +2.96% | -99.72% | 33409.394 → 5.189 | -99.98% | 9/0 | +3.07% | -99.98% |
| direct256_long | 41162.250 → 248.150 | -99.42% | 9/0 | +3.45% | -98.60% | 40824.950 → 7.233 | -99.98% | 9/0 | +3.47% | -99.97% |
| duplicate_rc | 487.631 → 5.575 | -98.86% | 9/0 | +4.35% | -98.24% | 485.734 → 4.375 | -99.10% | 9/0 | +4.57% | -98.47% |
| no_group_unknown | 309.312 → 5.326 | -98.18% | 9/0 | +9.64% | -97.20% | 307.741 → 4.367 | -98.54% | 9/0 | +9.22% | -97.51% |
| group_small_direct | 528.286 → 233.404 | -56.08% | 9/0 | +4.71% | -51.99% | 527.407 → 237.677 | -55.17% | 9/0 | +4.24% | -52.24% |
| group64_direct | 9564.010 → 3814.835 | -59.80% | 9/0 | +4.25% | -52.62% | 9536.412 → 3788.960 | -59.60% | 9/0 | +3.82% | -49.11% |
| nested_duplicate_groups | 1198.725 → 468.761 | -60.17% | 9/0 | +5.51% | -52.67% | 1195.282 → 468.770 | -60.25% | 9/0 | +4.99% | -38.79% |
| group_source_endpoint | 670.015 → 668.145 | +0.93% | 3/4 | +5.25% | +112.11% | 667.621 → 665.223 | +0.44% | 3/4 | +5.66% | +112.48% |
| group_target_endpoint | 715.131 → 706.540 | -0.16% | 3/3 | +5.13% | +30.02% | 713.928 → 704.599 | -0.55% | 3/3 | +5.31% | +29.79% |
| group_mixed_order_only | 773.664 → 796.579 | -4.88% | 3/3 | +10.75% | +58.60% | 774.557 → 793.058 | -5.09% | 3/3 | +10.59% | +57.90% |
| group_order_only_only | 533.651 → 248.410 | -54.10% | 9/0 | +5.89% | -46.70% | 531.186 → 246.693 | -54.33% | 9/0 | +6.00% | -47.05% |
| group256_trigger | 47325.233 → 46628.961 | -1.93% | 5/0 | +5.92% | +1.36% | 47173.406 → 46499.922 | -1.74% | 4/0 | +5.88% | +1.69% |
| responsive_lr | 16546.617 → 49.617 | -99.68% | 9/0 | +2.14% | -99.66% | 16339.975 → 7.647 | -99.95% | 9/0 | +2.89% | -99.94% |
| responsive_rl | 16303.843 → 49.750 | -99.69% | 9/0 | +3.83% | -99.54% | 16239.168 → 7.473 | -99.95% | 9/0 | +3.98% | -99.95% |

All 13 non-trigger cases show 9/9 wins in CPU and measured wall; no stable ordinary adverse under frozen gate (>5% paired median and all nine above both controls, corroborated by both clocks). Four trigger cases keep original filter/clone: source endpoint has +112.1% worst CPU outlier but paired median +0.93%; target endpoint worst +30.02%, paired median −0.16%; mixed order-only worst +58.60%, paired median −4.88%; wide trigger worst +1.36%, paired median −1.93%. These are not demonstrated gains for the trigger path. No evidence of stable adverse, not proof of zero regression. No-group unknown endpoint and duplicate Rc are typed controls, not an assertion of ordinary parser admission. A 64-node labeled chain is plausible; 256 nodes including long labels and responsive paired layout are synthetic phase stresses. Full stock render fit not verified.

## Allocation results
Separate Counting ELF, four independent balanced AB/BA pairs for each case. All four observations per arm match byte-for-byte on numeric fields. Columns below are **absolute requested live bytes** at baseline, max at actual sink (held), after drop, peak, then requests and cumulative requested bytes. Peak and held deltas are relative to the same preprepared baseline; these are requested allocator bytes, not OS or GPU memory. Every observation after drop equals baseline. Empty case requests zero on both.

| Case | A pairs 1–4 identical: baseline/held/after/peak/requests/bytes | B pairs 1–4 identical: baseline/held/after/peak/requests/bytes |
|---|---:|---:|
| empty | 852 / 852 / 852 / 852 / 0 / 0 | 852 / 852 / 852 / 852 / 0 / 0 |
| ordinary2 | 1344 / 1600 / 1344 / 1600 / 7 / 256 | 1344 / 1344 / 1344 / 1344 / 0 / 0 |
| direct64 | 24203 / 34067 / 24203 / 34067 / 131 / 9864 | 24203 / 24203 / 24203 / 24203 / 0 / 0 |
| direct256 | 94668 / 134100 / 94668 / 134100 / 515 / 39432 | 94668 / 94668 / 94668 / 94668 / 0 / 0 |
| direct256_long | 586193 / 871385 / 586193 / 871385 / 515 / 285192 | 586193 / 586193 / 586193 / 586193 / 0 / 0 |
| duplicate_rc | 2139 / 2659 / 2139 / 2659 / 11 / 520 | 2139 / 2139 / 2139 / 2139 / 0 / 0 |
| no_group_unknown | 1509 / 1773 / 1509 / 1773 / 7 / 264 | 1509 / 1509 / 1509 / 1509 / 0 / 0 |
| group_small_direct | 2638 / 3312 / 2638 / 3312 / 17 / 674 | 2638 / 2790 / 2638 / 2790 / 1 / 152 |
| group64_direct | 26606 / 37510 / 26606 / 37510 / 167 / 10904 | 26606 / 28798 / 26606 / 28798 / 1 / 2192 |
| nested_duplicate_groups | 4663 / 6320 / 4663 / 6320 / 38 / 1657 | 4663 / 4951 / 4663 / 4951 / 1 / 288 |
| group_source_endpoint | 2793 / 3475 / 2793 / 3475 / 17 / 682 | 2793 / 3475 / 2793 / 3475 / 17 / 682 |
| group_target_endpoint | 2793 / 3475 / 2793 / 3475 / 17 / 682 | 2793 / 3475 / 2793 / 3475 / 17 / 682 |
| group_mixed_order_only | 3110 / 3816 / 3110 / 3816 / 17 / 706 | 3110 / 3816 / 3110 / 3816 / 17 / 706 |
| group_order_only_only | 2925 / 3615 / 2925 / 3615 / 17 / 690 | 2925 / 3077 / 2925 / 3077 / 1 / 152 |
| group256_trigger | 104808 / 148072 / 104808 / 148072 / 647 / 43264 | 104808 / 148072 / 104808 / 148072 / 647 / 43264 |
| responsive_lr | 31960 / 41824 / 31960 / 41824 / 262 / 19728 | 31960 / 31960 / 31960 / 31960 / 0 / 0 |
| responsive_rl | 31960 / 41824 / 31960 / 41824 / 262 / 19728 | 31960 / 31960 / 31960 / 31960 / 0 / 0 |

Direct 256 short labels: 39,432 B extra held/peak → 0, 515 requests → 0; long labels: 285,192 B → 0, 515 → 0. Group64 direct: extra held/peak 10,904 → 2,192 B and requests 167 → 1. Responsive 64×2 batch: peak extra 9,864 → 0 B and cumulative requests 19,728 → 0 B, 262 → 0 calls. Actual trigger paths retain identical requested allocations. No budget, cache retention or content truncation. The remaining inner route_edges clone is outside measured scope.

## Native gate and risks
This candidate affects the preparation boundary, but actual native layout/routing/canvas still needs a full comparison. Exact TUI dev graph required: unchanged lock 46fdecb3d006924ea0fcb45959d1f5a05b46bff5, missing exact syn 3.0.9 previously observed, with remaining pinned UI/grammar graph. Do not substitute dependencies or claim a native result.

Native capture gate tracked alongside [DOT #3267](https://github.com/Qweasd123tg/proteus-modules-dot/pull/3267). Use exact baseline and candidate independently; run Mermaid crate tests and existing native oracle/Markdown/limits suites, then capture exact flowchart rendered cells and style order under plain, nested/grouped, endpoint, order-only, duplicate, wide fallback LR→TD and RL→BT scenarios. Require native A/B equality even where baseline differs from TS oracle. Confirm the first Layout owns unchanged Diagram and route results/locked routes match. Repeat on a real user TUI environment for rendering benefits; no measured whole app gain yet. Full native validation remains HOLD.

This report is source/phase evidence only, not an accepted numbered patch.
