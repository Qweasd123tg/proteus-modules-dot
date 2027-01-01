# Android IME edit-origin V1.1: measured HOLD (2027-01-01 UTC)
Independent reproduction of actual raw primary results, no additional run. Product not accepted and no numbered patch count. Current Android base `2bee191c3fa581e07a4e601913272ae873f3b685`; only `gpui-lab/src/draft.rs` source hypothesis after accepted #1347. No device, JNI, GPUI, whole application or memory measurement.

## Change and actual path
Java `ImeInput.java` emits the replacement's old UTF-16 range and new selection/mark offsets. `apply_proxy_edit` normally maps the old replacement range then maps the new ranges from the start of the mutated document. Existing #1347 shares selection/mark traversal on nearby wide composition only. The candidate reuses the old edit's proven byte/unit origin (unchanged prefix) when a real replacement starts at least 8192 units into the draft, old range is not the byte-tail shortcut, and all new endpoints are within the following 1024 units. It rechecks actual rounded units and uses original selection/mark fallback if ineligible. No retained state or wire change, prior #0904/#1347 behavior preserved. Source-only strict forward/reverse proof and typed Rust source fixture tests precede this phase. Actual normal Java source route is reachable; occurrence rate of 16–96 KiB drafts remains unmeasured.

Original `draft.rs` clean blob bffde820e75d5b379253216fd5036e82f47ab34b; #1347 composed baseline blob 2ac0896fde0c810299463baeaa3434fe847a3391, exact earlier patch SHA256 142d3c7604f8f66c29bd856f45b387f3adeba6aa45089d10354a3321559320fb. Candidate clean SHA256 53cca3c2eb37a1f61f6322247a0fbc7a3deaeae4a5a0f467947affe1bcee517b; composed exact SHA256 75a7f8fd87dbc7aa021ac8bbfa6b9027e4d7d99570cfd4bd52e69f93e572686f, post blob a6cbde78c7c311622b089a4a5b84bdfd8043e061.

## Actual phase identity and method
Same optimized ELF with exact old/new std-only Draft source paths. Only unrelated grapheme import/navigation omitted, no replacement stubs; actual Android UnicodeSegmentation 1.14.0 native gate remains separate. Rustc 1.100.1 commit 20ddd01716a87c0fcf06ae4752d85a4abc15bcdf, x86_64 Linux, edition2024, opt-level=s, panic=abort, CGU16, System allocator, no Counting. The actual timed loop applies two prebuilt packets restoring initial text, warm first pair outside timing; full exact old/new text, capacity, selection/reversal, mark and revision checked. 14 cases × 9 balanced A/A+B triples = 378 fresh timed invocations; all 14 parity scenarios × 32 pairs and 30 edge scenarios (15 parity lines) passed. Actual 379 process groups clean, 139.7175 s suite, CPU5, all 378 CPU and wall samples ≥20 ms and CPU≤1.1×wall+1ms; no invalid samples. CPU from thread schedstat, wall monotonic; results normalized to one actual proxy packet. Median old is median of each trial's two A means, median new is median B; paired delta is median of each B/Amean ratio minus one. A/A is median absolute A difference normalized by trial A mean. W/L counts B below/above both A samples.

| Artifact | Bytes | SHA256 |
|---|---:|---|
| draft-old.rs | 25498 | 23f238cd6b475e6144ba4f9d3489266c047a5daffbd062ed1a839598c358eda7 |
| draft-new.rs | 29233 | 6236fea857ca596cede9b3441f78715f5d28940f1405a318c9950f758417dd09 |
| fixture.rs | 9438 | 1c981240e6762ee14d66f7d72033a209dd4bcc6fba5985006aff2b4032e8e2ba |
| guarded-build.py | 11268 | f9ad45b4c1cfa8ffa955bf7365ee332d974148e938f3bc6f3ebccb32f85674f2 |
| run.py | 13274 | aaafef5943f859564cc07d6f3fe71c7dc6cabf6e55d2ad563bd5a064ca735251 |
| phase_supervision.py | 5438 | 537ecf995264b83c18c58e92bcff0090811a82622eec13eb12ea96e1f07f479a |
| ELF (identity only) | 4564144 | 20b88d8bf8b272580e7b0d7abad028660b1d3bf0d10ae1891abd8cd970dc8aac |
| build receipt | 21692 | 198fd5d424eebe59783ff999748bdc08ada288dc65bfbcaca1617c70f14fe341 |
| disassembly | 313569 | d66d1ecd8936ded733fd7d72b322afdb79cd908f66bc2d5485c915b62ec27950 |
| primary manifest | 3582 | 2646b4cb38d4cfbbe4f6e93ca62441d2e998e94c114d2874e35fcf01c297c1b0 |
| raw.csv | 37142 | 9c019466056bb56d0012a05c1384f329f54b821b74cd94683dbecb2fce216f45 |
| parity.log | 894 | 818c36a8ff262ca3ecdc18260aa7c3d29f76b9c249a2d8e5830fc2d8d5b5d87f |

## Full phase results (ns/packet)
| Case | CPU med A→B ns | CPU paired | CPU A/A | CPU W/L | Wall med A→B ns | Wall paired | Wall A/A | Wall W/L |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| short-commit | 145.06 → 147.77 | 4.95% | 13.27% | 0/4 | 145.98 → 153.56 | 6.01% | 7.42% | 1/5 |
| short-compose | 189.59 → 199.72 | 5.39% | 1.84% | 0/8 | 192.32 → 199.79 | 4.62% | 2.42% | 0/8 |
| short-selection | 94.39 → 92.90 | 0.46% | 4.53% | 3/2 | 95.12 → 94.76 | 0.07% | 3.70% | 2/1 |
| mixed16k-commit | 7933.77 → 4092.05 | -49.25% | 3.87% | 9/0 | 8008.45 → 4058.86 | -49.66% | 5.44% | 9/0 |
| mixed96k-commit | 45358.08 → 22399.17 | -49.82% | 2.83% | 9/0 | 45696.91 → 22537.41 | -50.09% | 4.28% | 9/0 |
| cjk96k-compose | 45059.88 → 22399.29 | -50.30% | 0.93% | 9/0 | 45121.93 → 22460.14 | -50.22% | 1.02% | 9/0 |
| mixed96k-compose | 45811.06 → 22733.73 | -51.11% | 2.66% | 9/0 | 46373.78 → 22882.01 | -50.85% | 2.66% | 9/0 |
| mixed96k-earlier-mark | 45760.81 → 45193.81 | -1.64% | 3.42% | 4/4 | 45686.69 → 45327.85 | -0.79% | 2.80% | 4/4 |
| mixed96k-far-selection | 22796.98 → 22802.85 | -0.70% | 3.55% | 4/3 | 22872.35 → 22656.02 | -0.89% | 2.58% | 3/2 |
| mixed96k-selection | 21803.42 → 22290.25 | -1.90% | 1.80% | 5/3 | 21861.79 → 22364.59 | -2.20% | 2.84% | 4/3 |
| ascii96k-tail | 1143.82 → 1162.87 | 0.10% | 6.77% | 4/3 | 1188.20 → 1167.20 | -1.14% | 6.69% | 2/2 |
| ascii96k-middle | 4395.69 → 2200.93 | -47.59% | 3.75% | 9/0 | 4363.12 → 2276.72 | -47.78% | 3.19% | 9/0 |
| cjk8191-commit | 11758.83 → 11799.91 | 0.60% | 3.28% | 0/4 | 11827.19 → 11887.02 | 1.14% | 2.62% | 0/4 |
| cjk8192-commit | 11771.42 → 5976.24 | -49.59% | 2.28% | 9/0 | 11789.17 → 5964.28 | -49.70% | 2.12% | 9/0 |

Strong target wins ~48–51%, with all 9/9 CPU+wall comparisons below both A samples. But short-compose is a confirmed ordinary adverse case: CPU 189.59→199.72 ns, paired +5.39%, A/A 1.84%, 8/9 B above both; wall 192.32→199.79 ns, paired +4.62%, A/A 2.42%, 8/9 B above both. Short commit's +4.95% paired CPU is not clear versus 13.27% A/A. Selection-only and other fallback controls do not establish a material consistent loss. The relative gain on long drafted text does not justify a common short composition penalty under the declared gate.

## Machine evidence and decision
Actual `Lane::apply` short-vs-wide dispatch and timed monomorphs have the same code size. False transaction has 611/611 relocation- and lane-normalized instructions identical. True candidate includes actual eligibility branch to `edit_proxy_from_origin` at 0x194f8. It calls `from_utf16_ranges` at 0x19540, `edit_resolved` at 0x19575, subtracts saved units and adjusts the suffix pointer and length before `from_utf16` calls at 0x1964b/0x1968f. No benchmark DCE. However the candidate factored `edit_resolved` with `#[inline]`; compiler under size optimization emitted the normal mutation as a separate wrapper at 0x197c1 (0x8f bytes, 5 saves/restores and a tail jump to shared body), whereas old `edit` at 0x1bdc5 is a single body (0x21f). This is a plausible source of ordinary composition penalty, not proof of causal timing. No memory/PSS or full Android claim.

**HOLD** V1.1. No native verification, no numbered patch, no additional timing by this peer. One simple optional source-only follow-up is `#[inline(always)]` on that single shared body, with actual ordinary machine proof and unchanged full gate before any acceptance. No data/layout/cache/threshold change, no claim this fixes the issue. If it does not restore ordinary path, stop rather than retune.
