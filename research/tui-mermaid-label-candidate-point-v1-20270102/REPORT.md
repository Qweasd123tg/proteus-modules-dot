# TUI Mermaid: reuse label layout while testing candidate positions

**Isolated release phase GO for CPU and allocation churn. Requested peak unchanged.** Native/render/whole application HOLD, no accepted number.

## Source and behavior
Repo `Proteus-harness/Proteus-tui`, base `27ce6da4fce8441bf6b4a56fea8926b9773da2f7`, AGENTS `e70a46b3e8907b472a6594868efb447192146d12`. Changed one file `packages/cli-rs/crates/mermaid/src/flowchart/routing.rs`, before blob `53b40185aa294439cb144787f781fd83769e3791`. Independent patch 2331 bytes, SHA-256 `368695d94f642f130e2cedbf904e626aca3f6463425446ec92c84c685853cd51`, two hunks. Exact standalone forward/reverse and #3265+#3270 cumulative source composition/reverse verified, no prerequisite. #3267 text and #3269 outer owner are disjoint; no additive performance claim.

In `avoid_label_overlap`, every unique candidate previously cloned the existing LabelLayout (Vec<String> padded lines, width, height) just to change Point. Candidate mutates only the local current.point; original point saved separately for width condition and fallback y anchor. Empty/clear early returns, candidate/segment order, seen/duplicate insert, budget decrement/cap1024, fallback up to199 entries and negative-y skip, exact hit/return route and all overlap checks retained. Original route and line contents unchanged; no new state, limits, caches, dependencies, security/runtime/API changes. Sole native caller: route_edges ascending label resolver; locked route bypass and earlier geometry unchanged.

## Exact isolated phase
Six full actual baseline source modules (geometry, text, entities, wide, flowchart types, labels), exact pinned regex1.13.1 family and unicode-segmentation1.13.3 graph. Actual candidate search after immutable ordered node/frame/route/other-label/connector projection; actual label layouts, text width (including Unicode), rectangle/frame/label/route path/connector predicates. No full IndexMap setup, connector construction, broader geometry or renderer measured. Parity-only trace generic; timed monomorph no-op. No artificial observation of cloned unused lines. Actual return Route cloned in both arms. Source cap10,000 bytes/line; finite 16-line stress labels under this cap, vertical 1024 candidate budget stress and horizontal 267 attempts, not proof of native layout reachability.

Actual release Timing ELF: measured old_search starts 0xcb320 and old candidate closure at 0xce990 calls Vec<String>::clone at 0xce9e7→0xdaa10; fallback clone at 0xcbde4→same. New measured search 0xc9160 still calls identical actual route_label_layout and edge_label_layout, but does not clone Vec<String> per point candidate. Actual allocator confirms. This is isolated machine code, not native application disassembly.

Both verifiers exit zero, 16 rows, 1,065 bytes each identical SHA-256 `dfee984f507dc380dc6d84a093e68603863a8d6f6e993517781a156cba30a842`, stderr empty. Exact A/B trace of attempts (including duplicate/budget), actual checks and fallback negatives; actual Route value/point/Rc identity, lines and dimensions parity and original Rc counts after drop. Independent witness recomputed from selected x/y and point count; geometry trace roster:
```
VERIFIED no_label 2 0 0 0 2 1 200230002 0 0 0 0 11 0 20000
VERIFIED clear 2 0 0 0 10 1 200230002 0 1 0 0 11 0 5000
VERIFIED first_hit 2 1 0 0 10 1 200230027 1 2 0 1 11 25 2000
VERIFIED first_hit_multiline 2 1 0 0 34 4 200230025 1 2 0 1 11 23 800
VERIFIED mixed_late 5 1 0 0 10 1 200830052 65 65 0 64 41 47 80
VERIFIED frame_label 2 0 1 1 10 1 200230027 1 2 0 1 11 25 100
VERIFIED connector_pair 2 0 0 0 10 1 200230027 1 2 0 1 11 25 2000
VERIFIED parallel_clear 2 0 0 1 10 1 200910002 0 1 0 0 45 0 1000
VERIFIED fallback_anchor 2 0 0 0 10 1 200810012 6 6 1 4 40 10 500
VERIFIED fallback_negative 2 1 0 0 10 1 200810003 6 7 3 4 40 1 500
VERIFIED fallback_fail 2 1 0 0 10 1 202010002 6 105 199 4 100 0 40
VERIFIED width_disabled 2 0 0 0 10 1 202010002 6 5 0 4 100 0 500
VERIFIED dense_vertical 2 1 0 0 34 16 200230012 1024 1023 0 1022 11 10 4
VERIFIED dense_horizontal 2 1 0 0 34 16 200230012 267 265 0 264 11 10 8
VERIFIED dense_line_paths 2 0 0 2 34 16 200230012 1024 1023 0 1022 11 10 3
VERIFIED dense_unicode_paths 2 0 0 2 25 16 200230012 1024 1023 0 1022 11 10 3
```
Columns: case, point/node/frame/other counts, width, height, witness, visits, checks, fallback entries, unique, selected x/y, repetitions. Dense line-aware Unicode width25 and height16, ASCII width34; all three vertical cases1024 visits,1022 unique,1023 checks. Fallback anchors exact (40,10), negative skip selected(40,1), full fallback fail199 entries/100 nonnegative checks plus four unique candidates and initial check.

## Timing, CPU and controls
432 System data rows, 9 independent balanced A0/A1/B triples per case. Times below µs per search batch; A median within-trial mean A0/A1, B median B. Paired Δ median B/mean(A0,A1)−1, not quotient of separate medians. Win/loss B below/above both controls; A/A median absolute spread; worst highest paired Δ. Wall measures actual loop, CPU includes READY/START/DONE synchronization floor. Dense reps3–4 may amplify floor; no claim of app acceleration.

| Case | CPU A → B µs | CPU Δ | Wins/losses | CPU A/A | CPU worst | Wall A → B µs | Wall Δ | Wall wins/losses | Wall A/A | Wall worst |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| no_label | 0.027 → 0.021 | -19.38% | 8/0 | +10.28% | -2.18% | 0.027 → 0.021 | -19.42% | 8/0 | +9.91% | -1.92% |
| clear | 0.635 → 0.595 | -6.51% | 5/2 | +4.34% | +30.00% | 0.634 → 0.597 | -6.10% | 5/2 | +4.27% | +29.76% |
| first_hit | 1.343 → 1.331 | -3.63% | 3/3 | +11.94% | +14.78% | 1.335 → 1.322 | -3.65% | 3/3 | +12.07% | +14.71% |
| first_hit_multiline | 5.427 → 5.200 | -6.76% | 5/3 | +7.19% | +9.36% | 5.396 → 5.167 | -6.71% | 5/4 | +7.20% | +8.82% |
| mixed_late | 7.256 → 4.896 | -34.85% | 9/0 | +17.75% | -23.58% | 7.088 → 4.673 | -35.38% | 9/0 | +17.59% | -24.21% |
| frame_label | 1.443 → 1.304 | -9.59% | 4/3 | +19.23% | +82.17% | 1.320 → 1.162 | -13.34% | 5/3 | +20.74% | +107.16% |
| connector_pair | 1.360 → 1.367 | -6.92% | 4/4 | +10.27% | +60.55% | 1.344 → 1.356 | -6.83% | 4/4 | +22.96% | +60.97% |
| parallel_clear | 0.624 → 0.659 | +1.11% | 1/3 | +16.19% | +39.69% | 0.614 → 0.644 | -2.72% | 2/3 | +16.66% | +40.06% |
| fallback_anchor | 1.742 → 1.538 | -9.94% | 7/1 | +4.81% | +36.31% | 1.714 → 1.497 | -10.49% | 7/1 | +4.76% | +37.13% |
| fallback_negative | 1.926 → 1.432 | -24.64% | 8/1 | +6.62% | +9.67% | 1.900 → 1.390 | -25.99% | 8/1 | +6.56% | +9.39% |
| fallback_fail | 6.971 → 3.168 | -50.68% | 9/0 | +20.30% | -17.12% | 6.671 → 2.877 | -53.00% | 9/0 | +21.12% | -2.35% |
| width_disabled | 1.791 → 1.545 | -12.91% | 5/0 | +9.82% | +0.01% | 1.761 → 1.520 | -12.92% | 6/0 | +9.44% | +0.59% |
| dense_vertical | 499.910 → 71.822 | -84.65% | 9/0 | +23.88% | -67.87% | 493.999 → 63.489 | -85.72% | 9/0 | +26.35% | -68.79% |
| dense_horizontal | 238.242 → 39.217 | -82.11% | 9/0 | +71.81% | -64.18% | 238.433 → 33.063 | -83.10% | 9/0 | +72.22% | -65.18% |
| dense_line_paths | 449.345 → 100.185 | -78.98% | 9/0 | +12.75% | -67.41% | 442.812 → 93.975 | -77.13% | 9/0 | +11.21% | -20.88% |
| dense_unicode_paths | 2540.476 → 1915.246 | -20.57% | 5/2 | +13.96% | +35.79% | 2532.624 → 1849.716 | -21.21% | 5/2 | +13.78% | +35.85% |

Dense vertical and horizontal and line-aware ASCII 9/9 below both A controls. Dense Unicode less stable: −20.57% paired CPU, five wins/two losses, worst +35.79%. Horizontal A/A median spread71.81%, all B still win. Parallel-clear paired CPU +1.11% vs wall −2.72%; no stable ordinary adverse. Other individual control outliers disclosed, e.g. frame +82.17% CPU/+107.16% wall, connector +60.55% CPU. No stable ordinary regression under frozen threshold (>5% paired median and all9 above both controls corroborated by both clocks); unchanged-source no-label/clear apparent timing improvements not attribution. The strongest measured gains are mixed_late/fallback_fail and dense path checks.

## Requested allocations
Separate Counting128 rows, four balanced AB/BA pairs each case. Every numerical field identical in all four observations per arm. All after drop equal baseline, A/B baseline equal. Each cell is absolute requested live baseline/held(at returned actual Route)/after/peak, then requests and cumulative requested bytes. Peak/held unchanged **in every case**; allocator churn, not anonymous/PSS peak gain.

| Case | A all4: baseline/held/after/peak/requests/bytes | B all4: baseline/held/after/peak/requests/bytes |
|---|---:|---:|
| no_label | 45782 / 45798 / 45782 / 45798 / 1 / 16 | 45782 / 45798 / 45782 / 45798 / 1 / 16 |
| clear | 45911 / 45927 / 45911 / 46289 / 15 / 839 | 45911 / 45927 / 45911 / 46289 / 15 / 839 |
| first_hit | 46208 / 46224 / 46208 / 46628 / 34 / 1860 | 46208 / 46224 / 46208 / 46628 / 32 / 1826 |
| first_hit_multiline | 53522 / 53538 / 53522 / 55202 / 103 / 6036 | 53522 / 53538 / 53522 / 55202 / 98 / 5804 |
| mixed_late | 46233 / 46273 / 46233 / 48077 / 181 / 7281 | 46233 / 46273 / 46233 / 48077 / 53 / 5105 |
| frame_label | 46784 / 46800 / 46784 / 47204 / 34 / 1860 | 46784 / 46800 / 46784 / 47204 / 32 / 1826 |
| connector_pair | 46016 / 46032 / 46016 / 46436 / 34 / 1860 | 46016 / 46032 / 46016 / 46436 / 32 / 1826 |
| parallel_clear | 46242 / 46258 / 46242 / 46620 / 15 / 839 | 46242 / 46258 / 46242 / 46620 / 15 / 839 |
| fallback_anchor | 45921 / 45937 / 45921 / 46341 / 44 / 2088 | 45921 / 45937 / 45921 / 46341 / 34 / 1918 |
| fallback_negative | 46216 / 46232 / 46216 / 46636 / 47 / 2130 | 46216 / 46232 / 46216 / 46636 / 35 / 1926 |
| fallback_fail | 46212 / 46228 / 46212 / 46632 / 341 / 6246 | 46212 / 46228 / 46212 / 46632 / 133 / 2710 |
| width_disabled | 45920 / 45936 / 45920 / 46340 / 41 / 2050 | 45920 / 45936 / 45920 / 46340 / 33 / 1914 |
| dense_vertical | 53949 / 53965 / 53949 / 84509 / 17753 / 1010332 | 53949 / 53965 / 53949 / 84509 / 379 / 61916 |
| dense_horizontal | 53951 / 53967 / 53951 / 63775 / 4865 / 279236 | 53951 / 53967 / 53951 / 63775 / 377 / 34244 |
| dense_line_paths | 54110 / 54126 / 54110 / 84670 / 17753 / 1010332 | 54110 / 54126 / 54110 / 84670 / 379 / 61916 |
| dense_unicode_paths | 54049 / 54065 / 54049 / 84353 / 39844 / 1297484 | 54049 / 54065 / 54049 / 84353 / 22470 / 414476 |

Dense vertical/line-aware ASCII each eliminate17,374 requests (17,753→379), cumulative bytes1,010,332→61,916 (−948,416). Unicode eliminates same17,374 requests (39,844→22,470), cumulative1,297,484→414,476 (−883,008); width grapheme processing remains. Dense horizontal4,865→377, 279,236→34,244 B. Mixed late181→53, fallback fail341→133. No-label/clear/parallel-clear exact allocation parity. No peak reduction, no PSS/FPS, no full-render/whole-product claim.

## Reproducibility and remaining gate
Exact runner20,999 bytes SHA-256 `50c774c9528b0a7719bd0e1b575ecb8f767dc047855b5b93b146e2d59b14fecb`: isolated System and Counting, CPU5, private empty env/cwd, bounded Linux per-child clock, own-child cleanup, 295s stage deadline and 15s child deadline, exact artifacts before/after. Both raw streams zero stderr, exits zero; all560 data records independently verified exact schema/order/roster/metadata/witness/results/COMPLETE.
- Timing432+COMPLETE SHA-256 `45b586e760f80935d0a46b3faaab084a7eef3513e793708943d31f209de4b791`.
- Counting128+COMPLETE SHA-256 `16f8588a063ac83f1ecaa3c414747e08d9f154428bb87ab07671e178819b5bd2`.
- 31 exact staged source/build/ELF/dependency identities:
  - `target/release/phase-timing`: `f65a790293e901054f0f3250b8082a6be5722aca9f1a4b107b34e979dcd5c2f3`
  - `target/release/phase-counting`: `edff6d0b9799949175de336367346e3305a0660d8b49c07ec069d97e806633ae`
  - `build-argv.txt`: `e094f8f98bf82db32c62b1d8a18127180bfc13470c822576d5d97cbf3704dafb`
  - `build.stderr`: `3fb8645627cb007b5c5b62171f186be532462c1b6b9ab676f26346031105441b`
  - `build.stdout`: `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`
  - `project/Cargo.lock`: `a36b1b70531ce77fd25e1d9cb066ca9a7f539f3c00633c07087e9d0c461c5d55`
  - `project/Cargo.toml`: `69f2e27eb471e81499f040f28aed7875c5d45a0be59409ae1b4b6742ac6cce1a`
  - `project/src/common.rs`: `cb94789fd0d548d43924cdafd4ba00392a2bd3a3441b506094ce479c8ecc094f`
  - `project/src/timing.rs`: `63d3f0e0517f09c3dc94efca17c029e3840613c62a5cec5ffdd52490959be591`
  - `project/src/counting.rs`: `dd0065eb2697a04a17175657784768e9cf22ba95d98132f96558836b5b88bae1`
  - `project/src/core/entities.rs`: `52bd41dad9f43f9ff6e4202824d0e9e246655817d05e7b84e1ea8584547a3595`
  - `project/src/core/geometry.rs`: `2b9ada1f742c02d063042debc66ea7ff8930cbaf05ef8e80cad08d7de408f3c2`
  - `project/src/core/mod.rs`: `ca8e262f95535c886a1639af1f8efd897d6532d33161bc4a910735a2bacb823a`
  - `project/src/core/text.rs`: `cc3dde7204223aede9b1161d04935815606db41590eda926e24f431c029df417`
  - `project/src/core/wide.rs`: `5b951954c48af7e4fc619329ade2354bd2e998c6b4921fbec88e6b24b2251615`
  - `project/src/flowchart/labels.rs`: `1652917b59e31382524cabee1935ba93a206896b544461fbf01827b869600d7d`
  - `project/src/flowchart/mod.rs`: `7200b961ef003a4d362e30f6fd53de864b1a272342ef68c09530a3af933c4716`
  - `project/src/flowchart/types.rs`: `b976ed88abeeecf0c95429f5848a34002015329b59e9f7bf0ab8701f00314b9f`
  - `cargo-home/registry/cache/index.crates.io-1949cf8c6b5b557f/aho-corasick-1.1.5.crate`: `c982642fa9e8606056828ee9a8505737230110bb1099153c79efe865c59d12ba`
  - `cargo-home/registry/cache/index.crates.io-1949cf8c6b5b557f/memchr-2.8.3.crate`: `cf8baf1c55e62ffcace7a9f06f4bd9cd3f0c4beb022d3b367256b91b87513d98`
  - `cargo-home/registry/cache/index.crates.io-1949cf8c6b5b557f/regex-1.13.1.crate`: `f020237b6c8eed93db2e2cb53c00c60a8e1bc73da7d073199a1180401450218d`
  - `cargo-home/registry/cache/index.crates.io-1949cf8c6b5b557f/regex-automata-0.4.18.crate`: `ad8553b9b26413251cbf30e620595c7a41b3887f03da04579c0e6b0d6a06b4b2`
  - `cargo-home/registry/cache/index.crates.io-1949cf8c6b5b557f/regex-syntax-0.8.11.crate`: `d6f6ff9a378485b298a5286656da665ba74413d36db0979633275d2e708145d4`
  - `cargo-home/registry/cache/index.crates.io-1949cf8c6b5b557f/unicode-segmentation-1.13.3.crate`: `c6f5d3c3b1bf09027a88a6bc961fc00497d651009560b5463668dc81b0fa87a8`
  - `cargo-home/registry/index/index.crates.io-1949cf8c6b5b557f/.cache/re/ge/regex`: `828206445ae8033b9013758d4fe951008e175a88e012afecf3c2b7a098648625`
  - `cargo-home/registry/index/index.crates.io-1949cf8c6b5b557f/.cache/re/ge/regex-automata`: `a2e7d02e545bcaff65aa1ee13adad24927672a6bb423fda8beedfaadbce59bd0`
  - `cargo-home/registry/index/index.crates.io-1949cf8c6b5b557f/.cache/re/ge/regex-syntax`: `a418b671215a6eb058b07db4a18a899fea83a7d021f1c75e0cf69acbf9664ca5`
  - `cargo-home/registry/index/index.crates.io-1949cf8c6b5b557f/.cache/ah/o-/aho-corasick`: `4156441537976dd99ca731553d93c89db304ba7bc2213fbbe058ba93ab698619`
  - `cargo-home/registry/index/index.crates.io-1949cf8c6b5b557f/.cache/me/mc/memchr`: `28ca091d1038b54f19f9fcb457d6899154b85c10e3620cdc7e24d65e66fb5695`
  - `cargo-home/registry/index/index.crates.io-1949cf8c6b5b557f/.cache/un/ic/unicode-segmentation`: `f57aba702941d9ade9e53ec867d2517ee11c7038915fa409ae71b2dcccecf34b`
  - `cargo-home/registry/index/index.crates.io-1949cf8c6b5b557f/config.json`: `5b943a2c6f7eb743f7308aba07bdbb47d9ae44aafecd832d7f15df186afbafb3`

Build exact same six registry archive/index pins and actual source using locked offline release in a fresh independent stage, one Cargo job; independently compare actual native route/canvas output and ordinary scenarios on target UI. Full native TUI dev graph still blocked by exact missing syn3.0.9, not substituted. [DOT #3267](https://github.com/Qweasd123tg/proteus-modules-dot/pull/3267) native capture gate: exact baseline A/B Mermaid crate and existing native Markdown/oracle/limits including candidate position and saved original width-fallback anchor, duplicate/budget/negative-y behavior, dense label placement and styles/cells. No accepted number or native claim.
