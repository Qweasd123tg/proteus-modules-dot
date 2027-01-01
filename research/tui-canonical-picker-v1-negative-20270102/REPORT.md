# TUI canonical display grouping V1 — negative result / HOLD

No accepted DOT patch, no claim of native TUI, full application, memory, filesystem containment, or authority validation. This is an independently inspected synthetic standard-library phase carrying the actual canonical POSIX display-grouping helpers; noncanonical/Windows cases only return an unchanged fallback marker.

## Identity

- Repository: Proteus-harness/Proteus-tui, baseline `27ce6da4fce8441bf6b4a56fea8926b9773da2f7`.
- Target: `packages/cli-rs/crates/tui/src/dialogs/worktrees.rs`, original Git blob `025974f8b8386fa7b3d763bcdfc5d69610684b80`.
- Applicable AGENTS.md blob: `e70a46b3e8907b472a6594868efb447192146d12`.
- Source-only V1 diff: 5,784 bytes, five hunks, SHA-256 `5189ea212035b5c86dd879348ec5d0e73be2d789148670baf0beb56c95b3d5ba`, strict forward/reverse source identity confirmed earlier. This diff remains unaccepted.
- Fixture source: 10,799 bytes, SHA-256 `c840f7a563a625e1d3f5fe36af0bbb83efe1da452f78e8ef1bb50cd9ebb65975`.
- Exact extracted old helper: 428 bytes, SHA-256 `f914b301a478cdaf5cd2f5c7520f7ae76d9144ccccbc904ca9bf054916f3e986`; new helpers: 1,246 bytes, SHA-256 `5dca3dfdd5666b97805bc3d357463c89b805789ee3c5f0d9e6786cac6193b1e6`.
- Release fixture ELF: 4,586,824 bytes, SHA-256 `ab59d295c3cb7e43f23f314d2745b82762053f2006ed7b5229a625277168e65b`.
- Build argv SHA-256 `324a0ea9106d59eaa8e3171fe5c36bdb473082ccb1cf6c6626a859a4415a53cb`; rustc 1.100.1, edition 2024, optimization level 3; build stdout/stderr empty. Independently inspected nm/objdump confirms distinct old/new group bodies, canonical checks, ordinary prefix loop in both, candidate 64-root/eighth-query gates, actual lazy collection and indexed ancestor traversal. No product binary claim.
- Corrected V1.1 timing runner source: 9,385 bytes, SHA-256 `4aac08ba35f90adfd81897efc0b944d59ec3216256568a9f80021bf93975b7ae`.
- Verify stdout: 471 bytes, 18 exact lines, SHA-256 `86202f8ed3041e1e8194c6102bf44a9fc60bb8f5eb78720927e8beb672c9c8a6`; stderr empty, exit 0 reported by owner of run. 17 fixture rosters plus 12,960 duplicate/nested-root oracle comparisons, no native product test.
- Timing stdout: 73,005 bytes, 460 exact lines (459 trials plus COMPLETE), SHA-256 `a46e7fcf4ea3e756ca0b8c5f46cdcb2f428588aff28e114f045ec00a6a0ae27c`, timing stderr empty, exit 0 reported by owner. Empty file SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`. CPU 5, all source/ELF/argv/verify checksums rechecked after run.

## Method

A is original longest-component-prefix scan in deepest-first root order. B retains that scan for ordinary inputs and lazily constructs a borrowed map for at least 64 roots on the eighth canonical query. Both carry the same comparator, canonical eligibility and result vector. Input preparation excluded from the timed group function; sorting, output construction and temporary map lifecycle included. The carrier projects the actual product path field to an already-sorted borrowed string; actual filesystem/authority code is not exercised.

Nine trials per scenario with three independent child processes in balanced A0/A1/B positions; A0 and A1 are the same implementation. Every trial identity, sequence, repetition count and positive clock fields validated, no missing/extra records. CPU clock uses the actual child process clock (small handshake overhead included); wall clock is the fixture's timed loop. Numbers below are median A0/A1 mean and median B per-operation in ns, followed by the separate median of the nine paired relative changes, not the ratio of marginal medians. A/A spread = median absolute baseline difference divided by their pair mean. “Wins” denotes B below pair mean; “outside” is B below both / above both. All signs are relative latency/CPU; negative is better.

| Scenario | CPU A→B ns/op | CPU paired | CPU wins/outside | CPU A/A spread | Wall A→B ns/op | Wall paired | Wall wins/outside | Wall A/A spread |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| empty | 12.22→10.85 | +10.00% | 4/9; 3/5 | 15.97% | 11.58→10.14 | +9.34% | 4/9; 3/5 | 15.63% |
| ordinary1 | 96.76→102.81 | +9.77% | 3/9; 1/5 | 9.78% | 94.83→103.38 | +9.17% | 3/9; 1/5 | 9.80% |
| ordinary8 | 658.15→712.18 | −0.59% | 5/9; 2/2 | 5.46% | 654.79→709.43 | −0.16% | 5/9; 2/2 | 5.37% |
| ordinary32 | 7319.49→7058.77 | −5.49% | 7/9; 3/2 | 11.37% | 7305.78→7041.04 | −5.40% | 7/9; 3/2 | 11.59% |
| roots63 | 11061.96→10824.15 | −0.59% | 5/9; 4/3 | 3.46% | 10952.53→10801.53 | −0.44% | 5/9; 4/3 | 4.82% |
| roots64_7 | 2822.87→2799.36 | −0.83% | 5/9; 4/3 | 3.85% | 2815.66→2789.58 | −0.78% | 5/9; 3/3 | 3.76% |
| roots64_8 | 3160.05→4856.51 | +52.19% | 0/9; 0/9 | 8.83% | 3153.23→4860.37 | +52.27% | 0/9; 0/9 | 8.76% |
| roots64_9 | 3338.48→4957.77 | +47.05% | 1/9; 0/8 | 6.47% | 3336.81→4948.14 | +46.55% | 1/9; 0/8 | 6.51% |
| wide512_hit | 3462655.12→636120.12 | −82.28% | 9/9; 9/0 | 7.58% | 3457982.81→632510.88 | −82.47% | 9/9; 9/0 | 7.56% |
| wide512_miss | 6530160.25→816282.25 | −87.60% | 9/9; 9/0 | 4.35% | 6528266.00→809225.25 | −87.67% | 9/9; 9/0 | 4.40% |
| wide512_deep | 4236695.50→4813656.62 | +18.11% | 0/9; 0/8 | 8.85% | 4234449.38→4807906.38 | +18.22% | 0/9; 0/8 | 8.76% |
| wide512_one | 9790.77→10412.53 | +4.13% | 2/9; 1/6 | 4.87% | 9762.22→10387.63 | +4.22% | 2/9; 1/6 | 4.83% |
| nested_utf8 | 267.78→238.01 | −5.01% | 7/9; 6/0 | 15.59% | 264.92→235.58 | −4.87% | 8/9; 6/0 | 15.72% |
| duplicates_wide | 28750.18→25657.60 | −3.20% | 5/9; 3/3 | 20.29% | 28739.65→25610.42 | −3.23% | 5/9; 3/3 | 20.31% |
| alias_child (marker) | 14829.30→12133.86 | −16.16% | 9/9; 9/0 | 2.45% | 14741.57→12098.16 | −16.21% | 9/9; 9/0 | 2.14% |
| alias_root (marker) | 2510.02→2988.04 | +13.66% | 2/9; 1/6 | 6.37% | 2480.03→2956.25 | +14.15% | 3/9; 0/5 | 7.43% |
| windows (marker) | 45.63→40.18 | −13.61% | 8/9; 6/1 | 7.40% | 44.66→39.67 | −11.51% | 8/9; 5/1 | 8.97% |

## Decision and remaining work

HOLD; no patch number, no promotion. The shallow 512-root/4096-query hit and miss wins are substantial and stable, but the candidate has reproducible +47–52% CPU/wall threshold cost and +18% deep-path cost. The source structure plausibly explains the former (index construction cost) and latter (hashing successively shortened long prefixes), but the causal magnitude has not independently been profiled. The ordinary one-root case and marker-only alias-root case show possible overhead; the empty control and one-root-wide control are noisy (wide512_one had one +524% outlier). Duplicate-root wide benefit is not stable beyond A/A variation. Marker timings cannot establish actual Windows/alias fallback improvement or regression; actual native fallback remains unchanged in source and untested.

No allocation metrics were collected; the local map adds transient index memory despite potential CPU savings. No native dependency graph or UI integration verified. Do not tune the root count/query count threshold around this synthetic corpus. Park the current implementation rather than increase complexity. A conceptual alternative, only if a later real profile warrants it, is a lexicographically sorted batch traversal with a component-prefix stack, then restore display order by original indices. This might avoid rehashing each long ancestor, but sorting and retention may outweigh any benefit, duplicate tie and nested grouping would need fresh proofs, and it is not proposed or measured here. Preserve existing implementation and continue researching other bottlenecks.
