# Negative results: TUI scroll anchor V2 and Desktop canonical diff text V1/V2

**Disposition: HOLD for all three candidates; zero accepted patches.** These are documented experiments, not product changes. Source equivalence and isolated improvements did not satisfy the ordinary-path performance gate. No application branch, shared dependency pin, or public wire contract was changed.

## 1. TUI scroll anchor V2

Base: Proteus-tui `ce0fb189766649bf7780018b6e11c98e517b1fb9`, accepted cumulative composition through DOT #1412. Affected source: `packages/cli-rs/crates/tui/src/routes/session/messages/list.rs`.

Hypothesis: within a mounted-row scroll-anchor search, snapshot the invariant native content origin once instead of reading it for every eligible positive-height row. Keep the rows-map borrow lazy so empty/excluded paths retain their previous behavior; maintain traversal order, tie handling, unknown rows, selection/anchor behavior and reentrancy. Candidate is independent on clean HEAD.

**Isolated verification.** Optimized exact extracted source (Rust 1.100.1 -O), native geometry fixture and existing unoptimized pinned renderer libraries; 156 native geometry comparisons, 288 source-matrix cases and held mutable-row empty/excluded checks passed. In an eligible N-row scan, origin queries N→1, row queries unchanged (2N→N+1 total native geometry queries). Across 351 isolated timing runs, selected phase medians A0/A1→B were:

| Eligible rows | Wall µs/anchor | B faster than both controls |
|---:|---:|---:|
| 60 | 16.93 / 17.15 → 11.31 | 9/9 |
| 120 | 48.85 / 38.51 → 28.02 | 9/9 |
| 240 | 89.81 / 87.27 → 53.24 | 9/9 |

Empty/excluded cases incurred roughly 12–16 ns fixed overhead; true zero-height and NaN handled in source tests (native nominal zero-height control actually yielded one eligible row). This is an isolated native geometry wall-time phase, not overall scroll speed. Child CPU also favored B in all 9 pairs at these sizes but includes startup/layout work.

**Integrated verification.** Exact matched cumulative A and anchor-only B binaries, one-job locked/offline `cargo test -p opencode-tui --test all --no-run --locked --offline` build, 12/12 selected native tests passed (anchor remount, paging, resize, selection, short/empty lifecycle, stream reflow, plugin and tabs cleanup). No separate heavy unit-test rebuild. Existing ignored `perf::scroll` on unoptimized native headless integration binaries: synthetic 500 messages/5,000 parts, 403 fixed commands; fresh processes and balanced rotating A0/A1/B order, no step captures, allocation-site sampling, omitted runs or tuning between batches. 27/27 first and 36/36 repeat completed expected command count. A0 and A1 use the same accepted binary; pair ratios are medians of individual ratios, not ratios of group medians.

| Batch | Metric | A0/A1/B medians (ms) | A/A | B/A0, B/A1 | B wins vs A0,A1 |
|---|---|---:|---:|---:|---:|
| 9 triples | CPU | 2063.737 / 2026.334 / 2112.432 | 1.0315 | 1.0649, 1.0646 | 3/9, 3/9 |
| 9 triples | Wall | 2145.801 / 2118.768 / 2180.548 | 1.0375 | 1.0571, 1.0583 | 3/9, 3/9 |
| 12 triples | CPU | 2426.070 / 1945.374 / 2627.620 | 0.8514 | 1.0209, 1.2880 | 6/12, 4/12 |
| 12 triples | Wall | 2447.523 / 2028.222 / 2682.287 | 0.8526 | 1.0503, 1.2721 | 6/12, 4/12 |

Secondary symmetric B/geometric mean(A0,A1) ratios: first CPU 1.0016/wall 1.0157; repeat CPU 1.1102/wall 1.1008. CPU A/A ranges .710–1.374 then .437–1.759. The repeat was slower than both controls in 6/12 triples and faster than both in 4/12. Large outliers and allocation-cluster variation were kept, not filtered. Rotation dependence and noisy controls prevent a causal diagnosis, but repeated slower direction does not meet the performance gate.

| Batch | UI-thread cumulative allocation bytes (A0/A1/B) | UI-thread peak bytes (A0/A1/B) | UI-thread kept bytes (A0/A1/B) |
|---|---:|---:|---:|
| First | 53,397,135 / 53,396,951 / 55,367,710 | 3,356,469 / 3,356,469 / 3,356,469 | 872,417 / 872,417 / 870,641 |
| Repeat | 55,367,710 / 55,367,710 / 53,396,951 | 3,356,469 / 3,356,469 / 3,356,469 | 870,645 / 870,641 / 872,417 |

Paired allocation churn ratios were near 1; all-thread peak medians 4,861,096 B for each variant in both batches. No stable memory win or loss demonstrated. Allocation traffic is not resident memory. Actual frame/loaded-row/anchor-call counts were not emitted; functional native parity is separate from this fixed-command perf scenario. No measured release, GPU, FPS, PSS or user's 50k-history result.

**Restoration.** Only exact Anchor V2 was reversed from the isolated cumulative source. Accepted #1412 composition, unchanged other paths and lockfile verified; exact baseline A executable restored by reversible move, B retained separately. Auxiliary build libraries were not asserted restored. No remaining candidate source, no additional timing/compilation and no acceptance.

Identity and evidence (SHA256 except Git commit and patch-id):

| Artifact | Digest |
|---|---|
| Anchor V2 candidate | `813f2bb674d7ba983def48cc47d7ccae83299432661a3db59227aad6edae345e` |
| Patch-id | `ff45a4a8db68653b4461515117e0bb6cdcce005e` |
| Exact integrated A ELF (#1412) | `60d094b7b558895cf07141eaa4b534a6fbde62d53c55a3b5ca020f3ba14b772a` |
| Exact integrated B ELF | `ae961a4b9bd77acc75e47cb9a6094ca96d5f56ab951a612cf4c22d07ba90aee1` |
| Restored cumulative diff | `2537c24cad2e2b9f3f4132933d606fb49611b09f5c6c3dcd5b3ff9a52cfb3347` |
| Restored list.rs | `f582ca94e26ce528c9e6b6bc7b331c684a8ebd5aa4e31eea156ce41f20657766` |
| Unchanged other-path diff | `052f2dc93a84fc3dbcea322209616e713c01d1174b1f934d85ed238ff6af5d04` |
| Unchanged Cargo.lock | `09771dfa222e7ebdd07d001c254871ce5e83a7992c5b4be0cc0e7ee5bd36f5c1` |
| Isolated REPORT.md | `cae5f795a86318fc5da1276e138221e035ea2fe4ef014e12c844c1afa11f766b` |
| Isolated timing CSV | `b4af158f66ec2d7cfbd61d63f5a5b777b9a7a6f243b2138f99352cbf87af8577` |
| Integrated native test results JSON | `021ed584a574288b14d82f31632c2cf4d8d18bdde38c857fafb68d8c139a89fb` |
| Integrated REPORT-integrated.md | `61be822160d87d5477267a57fe924fd2cee06b4f3ed098dd3653dbac14effcce` |
| First batch results.json (27 runs) | `4acc1bb6226e1043397219aa272262f7f4e690f3f7d4f87ff914331d69ed97b9` |
| First batch summary.json | `19e4a19444f5b6e0e4ba41a5adc75d1ed67270d816a89b41739c495656609b96` |
| Repeat results.json (36 runs) | `d2e705039d9c46d1249f01e861f0451c41ff91f589613d62e09e40d8476c66f9` |
| Repeat summary.json | `ecd4891cf529fb84de954c3095286d0c5abf51d0673af95861e7ea361a2695c4` |
| Restoration proof log | `db43a7edfa52b2408a2254db52b82672169dc7e0035b7247993369dc168ba8ea` |
| Final HOLD report | `6f4a8f43cb978254ecf61c7f0997484a275363c4bced0c53d1fe218eb7ec8ff4` |

## 2. Desktop canonical diff text V1/V2

Base: Proteus-desktop `640c101dd84a7333fa5d7c69e92f236d7501d243` with previously accepted cumulative patches. Both variants touch `crates/diff/src/{lib,tests}.rs` and `src/ui/diff/{row,syntax,widths,measurement_tests}.rs`. Neither was applied to cumulative application source or any app branch.

Hypothesis: one canonical owner of exact long parsed row bytes (threshold 4,096 bytes) may allow existing GPUI text preparation to share that allocation instead of allocating another copy for visible paint/width operations. Real producers are Git diff view and expanded chat patch review. Preserve tab expansion, raw clipboard bytes, no-newline suffix, parsed metadata and selection identity; no file-wide retained owner, dependency update or wire change. V1 adds an upfront tab-free scan; V2 removes it, adopts shared long row ownership and retains the existing render-time tab check. Clean retained GPUI views may not rebuild every frame; no repaint-frequency claim.

Both variants: 25,493 exact parser/projection row comparisons, including source bytes, offsets, line kind, metadata, clipboard, expanded text, width source, suffix and owner identity. Row size 64 B and text representation 24 B unchanged. Pinned GPUI SharedString 0.3.0 and SmolStr 0.3.6; rustc 1.100.1 -O. Generated real Git `--no-index` fixture 262,306 B has one legal 256 KiB line under 512 KiB input cap. V1 33 phases ×9 =297 same-image A/B/A2 timing rows; V2 39 ×9 =351, separate System timing and Counting allocator executables. No native application/GPU/FPS/PSS or actual repaint frequency measurement.

Selected wall phase medians (µs), ratio = median B/mean(A,A2), wins = B faster than that mean; ratios below 1 favor B. Very short CPU measurements can quantize to zero; not zero actual work.

| Variant | Case/phase | A / B / A2 | Ratio | Wins |
|---|---|---:|---:|---:|
| V1 | Git256KiB paint text | 77.074 / 0.037 / 54.383 | .001 | 9/9 |
| V1 | Git256KiB width text | 60.172 / 0.051 / 66.761 | .001 | 9/9 |
| V1 | Git256KiB parse | 52.610 / 68.605 / 48.901 | 1.426 | 0/9 |
| V1 | Unicode64KiB parse | 10.341 / 20.446 / 10.589 | 1.846 | 1/9 |
| V1 | Late-tab256KiB parse | 59.925 / 104.891 / 54.595 | 2.079 | 2/9 |
| V1 | No-newline256KiB parse | 42.701 / 72.773 / 41.198 | 1.721 | 0/9 |
| V2 | Git256KiB paint text | 44.982 / 27.503 / 39.693 | .650 | 9/9 |
| V2 | Git256KiB width text | 42.372 / 28.102 / 42.946 | .615 | 9/9 |
| V2 | Git256KiB parse | 37.977 / 35.974 / 35.605 | .960 | 5/9 |
| V2 | Unicode64KiB parse | 14.835 / 30.536 / 17.137 | 1.451 | 2/9 |
| V2 | Ordinary mixed parse | 76.127 / 76.634 / 68.826 | 1.201 | 2/9 |
| V2 | Ordinary mixed width | 1.939 / 2.456 / 1.907 | 1.279 | 2/9 |
| V2 | 4,096 blank rows parse | 226.330 / 287.663 / 261.523 | 1.095 | 3/9 |

V2 CPU paired control confirms text-preparation benefit on Git256KiB (paint .666, width .629, both 9/9), but Unicode64KiB parser ratio 1.492 (2/9; A/A relative spread .335) and ordinary mixed parser 1.208 (3/9; A/A .104), mixed width 1.372 (1/9; A/A .667). Blank parse and width controls are noisy. V1 costs align with redundant scan hypothesis; V2 shows material remaining regressions or unresolved non-regression. Timing noise is not proof that all differences are due to Arc.

**Memory evidence (both variants):** legal 256 KiB tab-free row preparation requests 1 allocation/262,160 B→0; parser + one retained presentation 525,111→262,967 requested live bytes (−262,144 B). Common raw input already owned before measurement; parser-only shared row header +16 B. Ordinary allocation/retention counts and row sizes unchanged. V2 tabbed long fallback paint/width counts exactly unchanged (retention +16 B only); the no-newline width suffix retains its former allocation path. These are exact phase allocator counts, not process memory. Other text selection/font/layout costs remain.

**Decision:** V1 HOLD because expensive long-line parser regressions outweigh unproven application gain. V2 HOLD because parser and ordinary mixed controls failed to establish no-regression despite removal of the redundant scan. No further thresholds/tuning, no native build, no product publication/count.

Identity and evidence (SHA256 except patch-id):

| Artifact | V1 | V2 |
|---|---|---|
| Cumulative candidate | `a94a66440e6c2ee9e309ac7f4c8b396c1a397784fe29ddbbcf9c1bd7a811f666` | `112315bfb6fb5bb9d72c8ae3b9f481550e076e50701d3881c2a568612942c647` |
| Standalone clean candidate | `eb815f40d699a9106563ef46be32c7f0bae2738eebd757cb7634d83c9afd144f` | `41e29716955cdba19c0f6dd8a22ce3236fd53dcfd00ea2b46ace5a3c8e3f3773` |
| Patch-id | `28611097a428352537672d2e090ffd371ac38c5a` | `eecdb59c5fb93dcc8b9aae058b73b65194229292` |
| Fixture source | `615122480553ca83637c505accf521b6bf0914d07d963a5770929092665fb7d3` | `e9ab0e6947cf091257073940ad5d49645f6b7fed74586ac1e4e189511e6a27a5` |
| System ELF | `6b130d00f051063bc886a46aec59b9eb4cbfd4e7af6f8b02d7cf0732aaef1497` | `028519b8d74a70e4deb247c00bbb366a69b3d65c56eb76ab1c93e21afda75d45` |
| Counting ELF | `88d3262ce10a71b94ee24feec3db442d460294dd4274281bfe1ac858900aaf7b` | `494c542b4ca94def9c3f091111ed9bb67f01eecbdc52deab6c7508d8b3dd6308` |
| Raw parity log (same exact output) | `dd5693fdfe15d35f67abef5aa3d37c6bec45c9ad77f53e2c239fbf83810a6bb8` | `dd5693fdfe15d35f67abef5aa3d37c6bec45c9ad77f53e2c239fbf83810a6bb8` |
| Raw counting.csv | `f1f2f0c6b9bf69e481b5baebcf462a3b76d50c64d9f55dd1bbe0d33f6b45e14d` | `35caf6a3386d44f61db774df449b9be4b20810a2097fe5e09e26e69f0cc73ef8` |
| Raw system.csv | `ce8b1351fc0ce69792ba08b80c40cb00b36b12383677343b068cc1193af114c6` | `6cda51f436bf39bc5c09b940b2f27d9f73713d2aa77ba60cc3f9dfeedb01c418` |
| HOLD-report.md | `d0eea2182d08fa84167307e193d04651ed977a1d2413c55ddaa186b6c8a73ffc` | `259ee72ce82d92ff3f462616f66d4fd2e6a3a1ce91147a59ccf2035aa4708729` |

## Takeaway

Isolated elimination of native queries or one visible text allocation is insufficient when actual integration or ordinary parser paths fail the acceptance gate. Retain exact negative evidence and pursue a distinct profiled architecture path; do not assign patch numbers to these HOLDs.
