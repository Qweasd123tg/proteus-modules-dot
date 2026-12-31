# Architecture audit — negative results, 31 December 2026

**Documentation only. Zero accepted/numbered patches.** Four investigated cuts (six candidate versions) have been held, not shipped. No application branch, dependency/pin, vendor, protocol or authority change is proposed by this record. These results prevent repeated investigation of promising but currently unqualified paths. A measured phase reduction is not system-wide RAM, CPU, FPS, or startup improvement. Ordinary controls are an acceptance gate even when the large input wins.

## 1. TUI: retained generic tool-detail actions — HOLD

TUI HEAD `ce0fb189766649bf7780018b6e11c98e517b1fb9`; accepted cumulative through #1412 (DOT PR3213). Exact candidate V2 SHA256 `aedfc70ada309b912b38ca6354de391243694bb537b1164a62196986ef52c191`, patch-id `cd39dc9ff9b4e09626820882f7af31cf9845c156`. Paths relative to `packages/cli-rs/crates/tui/` and Git blobs:

|Path|Before|Candidate|
|---|---|---|
|`src/routes/session/messages/list.rs`|`fd4524f30c4c6d7c29e6e6d85831c12a6c126e6c`|`636be1789fc64b1c257b2c1ba84eb3ecefa6d23c`|
|`src/routes/session/tools/dispatch.rs`|`1e852240e8d3beeecdda789edd651c4c8c451924`|`f49ad7f6568e7228ffb9db241230abeefaf46394`|
|`src/routes/session/tools/generic.rs`|`f6cfe034e119a15f679c17683eb4fddd7df2f932`|`c8fdddf1686ac6109f60903813a5169fcfa61934`|
|`tests/all/tools.rs`|`15c4792ad9395769e4d18587c712dceb55298878`|`614256e4500eeb27483c38094452138132b9da0b`|

Existing mounted Generic sibling rows repeatedly allocated a formatted composite disclosure key and click Rc. V2 reused the existing immutable Rc action only with exact legacy key equality, same Toggles Rc and Events Weak owner, matching click target and code mode. Collision behavior, old-action target, anchor/selection, media, claims, permissions, errors, width and summaries remain on the old behavior. Source review GO; exact standalone stable20 ownership phase (optimized pinned Rust1.100.1) 253.94→41.24ns/action, paired −81.47% (7/7); 20×200 events12,000→60, allocated536,000→2,680B, same kept2,320B. Changed-key/target miss costs +25–32ns. Native functional integration **15/15 PASS** (actual sibling events, open/selection/resize/retarget/claim/permission/error/media controls). Standalone native dispatch collision/shape unit tests were not linked/run.

**Actual native headless A/B**, same independently linked pinned unoptimized A/B, private synthetic profiles: run 1 =84/84 processes, 7 rotating triples each tool_stream, tool_rows, open_long, short_generic; run 2 =72/72, 12 balanced triples each tool_stream and open_long. No discarded sample. Each paired B/A divides B by mean(A0,A1); A/A is median max/min. The actual stream fixture has 200 deltas; source establishes ten direct LSP Generic rows in the default layout, not an instrumented mount count. No assumed phase-to-app scaling.

|Scenario / metric|Run 1 paired B/A|Run 2 paired B/A|Combined 19 pairs|Combined wins / A/A|
|---|---:|---:|---:|---:|
|tool_stream UI allocation events|.91127|.89075|.89460|19/19, 1.02200|
|tool_stream UI allocated bytes|.99100|.97421|.98243|16/19, 1.01480|
|tool_stream UI peak / kept|.98763 / .95816|.98668 / .95500|.98727 / .95635|14/19 each, 1.00053 / 1.00192|
|tool_stream Probe CPU / wall|1.09898 / 1.10869|.98777 / .96383|1.03951 / 1.00037|9/19 each, 1.08255 / 1.07131|
|open_long Probe CPU / wall|1.08144 / 1.09457|1.08362 / 1.08634|1.08144 / 1.09092|5/19 each, 1.23163 / 1.22904|
|open_long external CPU / wall|1.33350 / 1.36403|.98925 / .95069|.99519 / .96228|11/19 each, 1.21050 / 1.22372|

Combined tool_stream median UI alloc59664.5→52911 (−10.54% paired) is real; no robust CPU gain. Plain open_long allocation, bytes, peak, kept effectively identical, other first-run ordinary controls noisy/neutral, but its timed UI phase repeatedly trends +8–9% slower; cannot certify absence of ordinary regression. No whole-app memory claim. **Final HOLD**, not a unit-link or source-publication candidate.

Restoration verified: candidate-only reverse, all four exact original blobs, no untracked inputs. Accepted diff identical to saved A SHA256 `2537c24cad2e2b9f3f4132933d606fb49611b09f5c6c3dcd5b3ff9a52cfb3347`, rejected B diff `72e71faadfb1e933e454fe26bd7c54fdeee8ac92d9f27cfda401d6588f839cec`; Cargo.lock unchanged `09771dfa222e7ebdd07d001c254871ce5e83a7992c5b4be0cc0e7ee5bd36f5c1`. Native A restored at its original executable location SHA256 `60d094b7b558895cf07141eaa4b534a6fbde62d53c55a3b5ca020f3ba14b772a`; B preserved separately by reversible move SHA256 `32dcaca84c0b0d0a0e3d6f15410d470d35f9685bc1ba11c1e7b00102de063a8b`. No pending source, no deletion.

Evidence SHA256 (artifact labels, not distribution links):
- Phase raw `da2101234e1e2b7973115644d9f08491f72a84964a2192d1e2bb0eaf4a3c2327`; functional raw `eaae555fc5a049c1a4114db9d94bee843f43c17645e2a06d1db7a1f84e759cc5`.
- Native run 1 manifest `90708fd9c1c11ce9d0bfae94e2cbd5a37b55c788e01ac7c0468babf53858e9bf`, raw JSONL `868b3525bfd1aa5c883453cba47140c447c4a3691050c0f0b53285c9ca1b9c58`, summary `e12dbd5175523476fe760066e4aee8ba1601af10e0c1bbd09184571be7108360`.
- Native run 2 manifest `f378c011341ea881db3c592badcc5bace3481e08dddeb5c77517eaf324533b9a`, raw JSONL `9b2baa2621f62472dead2ab4f9ea9d0ef336abad974deb961cf1cbde08c22ac2`, summary `25b7f97c14a7251223d130dd4d5667d22d9cb46cc3c7cc32f821a743dab9f6d9`; final restoration/HOLD report `7a4b873fe8134cafa1f6e53949f738f809e080571634621568d5b6949092ff17`.

## 2. Desktop: repeated disclosure expiry/prune scans — V1 and V2 HOLD

Desktop HEAD `640c101dd84a7333fa5d7c69e92f236d7501d243`; only `src/ui/motion/disclosure.rs`, exact HEAD/cumulative blob `7a23a62a8a59958728650ebd5da6b82a680f2938`. V1 after `4a20a71b2074871c727c2cdb890c8ffa8d808f7a` (`50ee654d49acded269da18bd063e7ee026d17c24dd037f31ec909f4f812d0a5f` patch SHA256). V2 after `2efb5cf44e06b29af0e426b06c5a870ff64986f4` (`fa1989bc65a400f9972dff73231d355b6be5aac98234864afbc6307464a9431d`). Independent alternatives, not stacked with the owner-running candidate below. Both forward/reverse and source-reviewed; no product apply or native app build.

Actual DiffView fold_all can record many simultaneous disclosures; Core pinned commit cap1,000 rows/512KiB, Git worktree page40. Existing repeated retain scans newly created maps. V1 conservative min-start certificate skips known-unexpired entries; V2 outlines wide route at len≥16, leaves small retain behavior and resets certificate on policy or shrink. Exact time/easing/state/owner/key and capacity parity: 51,212 and 51,224 respective snapshots in independent System and counting fixtures. Extracted source fixed-clock phase only, not actual displayed UI. Pinned Rust1.100.1 `-O`, CPU5, 9 A/A+B brackets per case, operation counts separate from timing. No allocation/residency gain inferred from scan count.

|Whole batch|Old→V1 value predicates|Old→V2 value predicates|V1 CPU median μs; paired Δ,wins|V2 CPU median μs; paired Δ,wins|
|---|---:|---:|---|---|
|40 fresh|780→0|780→136|21.017→10.556; −39.04%,9/9|13.499→8.998; −33.36%,9/9|
|40 reversal|2,380→0|2,380→136|33.213→10.670; −65.95%,9/9|40.857→15.617; −60.65%,9/9|
|1,000 fresh|499,500→0|499,500→136|5,071.545→195.739; −96.23%,9/9|6,839.905→333.452; −95.47%,9/9|
|1,000 reversal|1,499,500→0|1,499,500→136|15,630.862→333.529; −97.64%,9/9|17,167.131→335.148; −98.06%,9/9|
|1,000 staggered crossing|1,500,499→999,999|1,500,499→1,000,135|17,736.293→12,332.542; −26.00%,8/9|16,836.304→13,332.527; −28.02%,8/9|

Ordinary gate (paired CPU Δ; old A/A median absolute change): V1 one-expired +19.55%, 2/9, noise17.08%; one-reduced +22.97%,4/9, noise14.04%. V2 has identical small predicate counts but one-active 234→267ns, paired+23.09%,1/9, noise17.03%; wall231→276ns paired+27.09%,1/9, noise11.30%. One-expired paired CPU+27.07%,2/9, noise23.23%; reduced 40→60ns, paired+47.71%,3/9, noise15.22%. Threshold15/16/17 tested; no claim that identical short algorithm implies identical execution cost. Broad win strong, small absolute costs tiny, but strict ordinary gate rejects both. Native test-only DiffView fixture not compiled/run. No further tuning or acceptance.

Evidence SHA256 (System timings and exact counters): V1 report `1901d80c3ad3e42b139d19d56482bd06e1d894c9c4d28e5af1383b077a9ac724`, System raw `3f9db2f925cbe9f6db26fd35a758a3fbdd487b555fb67b29ae1a6043e812deab`, counting raw `053d44b1b21137620977a751f24f6db9570e80ef0a6113d2f8fc974704904884`; V2 report `5030fed6a1826f8067c153167b211737ba1afcdf30238b1a2a7b0ad59572a440`, System raw `0191e9750358712462ade1c056b33567f19d04c02a180c71ab1e277d72530f52`, counting raw `75427fb4e0e88b861bc5cee9ab3a456e6acb136ad68db28d4c4db2a9da9c7d54`.

## 3. Desktop: settled owner-running scans — V1 and V2 HOLD

Same Desktop HEAD and unchanged preimage `src/ui/motion/disclosure.rs` `7a23a62a8a59958728650ebd5da6b82a680f2938` as §2. V1 candidate blob `95ac5fcf2fd162689622796e7bb0a13c89415ea5`, patch SHA256 `2417f74ca2c8e9644b062889c4ca5c7cbc1a4747dfe75a31f7f837153cad4848`; V2 blob `29dfa4ff6225378acdca672ebd60e5e17401dd89`, SHA256 `d31e6c4840f68ceceddf36ca8eac5e309aa485de5fc23c069094d34dd247dfc5`. No candidate applied or stacked. All Tween entries use uniform SLOW260ms. V1 maintains conservative max start clock and skips owner scan only after all clocks could expire; replacement/older times keep upper-bound safety and policy clear resets it. V2 checks first matching entry normally, broad capacity≥32 (including sparse maps after prune) only then applies expiry bound. Synchronous owner/window identity, saturation at pre-start time and entry counts preserved by source/invariants. Exact standalone time/owner parity 153,992 V1, 154,200 V2, unchanged map len/capacity. No displayed frame/render wake trace or application native claim.

Actual raw CPU/wall fixed-clock brackets: 16 cases×9 V1 and 24×9 V2; old center=(A0+A1)/2. Below selected wall medians ns/query, paired % vs old center, wins and median symmetric A/A variation (100×abs(A0−A1)/old center), recalculated from all preserved CSV rows. Separate medians do not necessarily equal paired delta.

|Scenario|V1 old→new ns; paired Δ, wins, A/A|V2 old→new ns; paired Δ, wins, A/A|
|---|---|---|
|empty|8.850→14.031; +58.55%,1/9,50.27%|5.891→16.519; +153.74%,0/9,41.45%|
|one active|22.311→31.977; +38.37%,1/9,35.45%|18.353→25.941; +33.37%,0/9,25.06%|
|one foreign|11.141→18.253; +95.76%,1/9,32.47%|8.168→11.407; +25.59%,0/9,23.98%|
|40 expired|483.551→15.453; −97.44%,9/9,19.47%|539.902→32.198; −94.06%,9/9,10.24%|
|40 active|30.677→57.681; +81.38%,0/9,13.52%|41.450→44.731; +4.36%,4/9,16.15%|
|1,000 expired matching owner|13,319.266→11.007; −99.92%,9/9,23.81%|15,451.199→21.301; −99.85%,9/9,39.91%|
|1,000 active first match|35.482→63.237; +90.92%,0/9,17.94%|35.607→38.596; +10.76%,3/9,21.23%|
|40 newly toggled|22.345→26.411; +24.96%,0/9,16.18%|61.279→74.871; +39.10%,3/9,25.91%|
|sparse empty after 1,000|not tested|4.034→10.603; +172.93%,0/9,31.11%|
|sparse one active|not tested|18.701→25.824; +50.72%,1/9,15.90%|

CPU corroborates ordinary loss: V1 40 active +77.84%, 0/9, A/A15.32%; V2 empty +157.79%,0/9,42.23%; one-active +35.00%,0/9,26.42%; sparse-one-active +52.37%,1/9,18.41%. Broad expired matched-owner scan elimination is real in isolation. V2 short sample CPU scheduler granularity includes zero duration for some 1,000-expired-owner measurements; use its independent wall rather than claim zero CPU. V2 did not remove small/sparse regression; maintaining clock on update is also extra work. **HOLD both**, not a basis for a release FPS claim or native patch.

SHA256: V1 raw CSV `9891879c21c3cfedd5e90e91c93e91636335addc834d0a5752832e9c9abf8246`, parity `58657e76efc1ebf373eaf4266070b4534de65a64a1255ecd8aac4410be960b1c`, fixture executable `462d476a6ddf801d84427cc34dcbf2c8fa1ce7a988145a23d2cfd7bff8808785`; V2 raw CSV `fd6c09fae980f0a228639946e0eb5fdd188ad55ce04a781d0129046a9afb0c81`, parity `a6a3c58ad7c9c770d60dc3fc9c5b08314c1f2eda79c6a6188e011962e43271c3`, fixture executable `e3ed835e96d845fcd334bfb00b44a23f36cc5f6c1c6fb074e7a0c9fc150b209e`.

## 4. TUI: reuse Changed repeated-address vector owner — HOLD after long controls

TUI HEAD `ce0fb189766649bf7780018b6e11c98e517b1fb9`, captured pre-#1412 cumulative diff `e521f8c4b5615bfe526be4cadce222e4122b0fda0e52bb22b6d34dd0a83460b8`; same file preimage independently verified after #1412. Only `packages/cli-rs/crates/plugin/src/surface.rs`, blob `90cea4559f359bad1117622c4e4001253ce57a3e`→`3d3436ab352d666a3699b501ffd532c65a204dd0`, patch SHA256 `20b2ad4ce20088786974c358fa737dda694380ada1d78ddcdbfea765bb61fe61`, patch-id `cb5e64ab5220f977b0c2659df017687df31f344d`. Candidate checks exact single message tuple, IDs≤128 bytes, equal prior vector and empty unrelated vectors; reuse owner and copy flags, otherwise existing clone_from. No ABI/contract changes, no stale retained high-water, no reordered/deduped records or altered local/full merge. Actual producer appends live content addresses; sampled clone sites justify examination but not actual eligible mounted-call count.

Isolated exact phase System/Counting both96,800 parity; linked actual ABI2/2; no full native Cargo/app build. First273 System processes (13 cases×7 triples) and26 separate Counting. Eligible stream CPU paired−76.67%, tool_stream−76.26%, UUID−74.40%, boundary-equal−68.08% all7/7; absolute ~0.1µs/call. Six *modeled* mounts ×1,126 stream batches allocation20,268→0 and bytes439,140→0, retained capacity390B unchanged; modeled tool stream3,618→0/79,596→0, retained396B unchanged. Counter zero new requests is not zero live memory. Initial fallback controls long+15.85% (3/7, A/A15.29%), changed-early+11.92% (2/7,26.22%), two+13.13% (3/7,26.86%). No extrapolation to app fanout.

Same linked System binary follow-up doubled per-sample work, 12 balanced triples each six controls (216/216), digest/capacity parity. CPU paired B vs old mean, A/A from recorded summary:

|Control|Median A0 / A1 → B ns per call|Paired Δ, wins|Median absolute A/A|
|---|---|---|---:|
|empty|71.44 / 72.29→71.17|+3.75%,5/12|8.35%|
|changed-short|163.81 / 145.22→172.70|+4.06%,5/12|11.78%|
|changed-early|155.92 / 164.83→148.91|−9.46%,8/12|25.87%|
|changed-late|177.07 / 183.87→227.00|−3.88%,6/12|10.76%|
|long|174.96 / 185.92→198.61|+10.89%,5/12|16.57%|
|two|199.53 / 201.06→204.36|+1.03%,6/12|27.28%|

Large fractional reduction in narrow phase does not establish material application benefit: eligible product invocation count unknown; absolute benefit tiny and long fallback remains directional +10.89%. **Final HOLD** under ordinary/relevance gate. No new code or publication; no candidate source applied to the accepted cumulative checkout.

SHA256: report `e21bf68064826cb34a3b2631c5ab2feb08df5fdd789738a391c2092dbcc4323d` (initial result), first System raw `081f5ca45dcf33b52238aeade3d5a4529bd779069d5ff59d3e2ab235db6b1c64`, counting raw `fcaa4991919acb2007cb94d0fbe00e61745c96368a492410d87a66341e06a8f8`, summary `b3e78f2d461e3be89ac15bded68e460f344ebbb0aceb027ba5176804feec79c1`, long-control raw `9887bb1d1f0fe8833f893753078d102584262a0ff58071c47478e9a752cefea0`, long-control summary `1708c95b085ef09d5059a4076bd312bac4aab1a4a9ecb7835c60bd449463e15e`.

## Disposition

No source diff from these four findings counts toward the architecture patch target. No application source or pinned components were changed by the final accepted state. Revisit only with new native evidence or a meaningfully different architecture that avoids the measured ordinary-path costs; do not re-label old fixtures as app acceleration or exclude unfavorable paired controls.
