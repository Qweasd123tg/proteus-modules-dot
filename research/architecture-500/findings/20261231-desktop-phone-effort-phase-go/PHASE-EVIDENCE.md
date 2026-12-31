# Paired-phone effort update: local phase evidence

**Local phase GO; native Desktop and device verification pending.** No claim of whole-app speed, PSS, transport, or default chat rendering improvement. No full application was compiled or run. This evidence is from one exact source-linked optimized Rust/System binary, not two independently linked applications. The ordinary gate found no stable material regression after preserving the first series and repeating all questionable controls.

## Source and invariant

- Desktop base: `c7b0e3d525535edc74eb17daf7a584e51366251c`.
- Candidate SHA-256: `2dab94114f7b5dc1e3df584e06b14fdfb8896cd8db77efc729603d2d6f5cd8d7`; stable patch-id `bc3d867f76d46a063c3ce98808e848844edb02f3`.
- `src/ui/chat/mobile/options.rs`: `7eb55f83f184c528fcba0360b0abcb55567d6724` → `af1159129eddcd26d09a7cdce31ed70c0b888946`; `src/ui/chat/mobile/options/tests.rs`: `fe739848ad1d8daf10fb16289dcaa7f95dcdfe42` → `3ad09e6f5346ae4343b800145fa199094aee064f`. Strict isolated apply/reverse plus independent source peer verified. No shared source, pin, protocol, authority, IPC, or cache change.
- Old `set_option` constructs the complete model Menu before any update; effort/unknown/busy requests need no grouped model catalog. New `update_option` retains full fresh config and window policy reads, Busy priority, model route visibility/hash, active binding, sentinel exclusion, normalized hidden effort filtering, exact deduplication/choice strings, stale denial, permit check, update/refresh order. Only model requests build the same Menu. Read/settings construction uses the same extracted iterator as effort validation. Unknown/denied IDs never authorize a write.
- Actual pinned Core `d897559b8649eb3a775c55ee1622443a9131371e` config_summary/model_selection produces active + inactive model options, plus active legacy select choices; no row count cap. API catalogs are bounded by the provider response and IPC frame, not this row count. A 4000-row typed provider shape with 11-byte IDs and labels, 512-byte descriptions and 3 efforts fits the producer model-catalog bound; the fixture config is 5,068,935 B. A complete settings JSON reply 2,616,398 B can exceed the direct Options cap; the fixture is a local config/validation phase rather than a claim that this entire Options reply is accepted. Providers/editor uses a distinct legal reply shape. No measured prevalence. Synthetic raw empty/high inputs are local parity only; actual Core validates its encoded effort choices.

## Method

Exact extracted local Menu/update/settings/Policy/Picker and real pinned ConfigSummary/remote types; excluded Chats API, network, Core and unrelated UI/catalog publication. One held typed config per invocation, no per-iteration clone. Actual output/result consumed, dropped each iteration. Rust 1.100.1 `-O -Ccodegen-units=1`, warmed pinned dependencies, System allocator; thread CPU via rustix ThreadCPUTime and phase wall; separate process CPU/wall. CPU8 fixed; 9 rotating A/A+B triples per initial case, 12 per repeat. B occupies each triple position equally. Ratios are median of per-triple B / ((A0+A1)/2), not ratio of separate absolute medians. A/A noise = median max(A0,A1)/min(A0,A1). All 702 timed invocations + four parity runs (198 exact checks each) exited zero; no stops. All logs/results/rotation/expected/summary were independently verified. Exact source fixture and build hashes unchanged between suites.

| Source / build artifact | SHA-256 |
|---|---|
| candidate | `2dab94114f7b5dc1e3df584e06b14fdfb8896cd8db77efc729603d2d6f5cd8d7` |
| fixture | `7be777094f7a048fc2ef1c7f5b2815602dd88927431f0a9e4c207e65dd4c296a` |
| extraction | `fdfb0b2fe6bcaa521b8db83e4354e8cae026422c62b1da0954a3c3424c9ffa97` |
| source A | `318c267e0f54fc120e3317fd28f3593a426dbf32241d413b2f5b3c3c3394eace` |
| source B | `6fb5cbe6d0d27a92cb4d6c1113572e6c9045b454ede8a444d3eeee9aad26b210` |
| picker owner | `b9aec55188cea40d3ed3b9a8f8ebdb1751730614d3060fc537bd2f8aae9e217f` |
| policy | `40c63fa64e656f7a55225f6450c5d94d23fc438011b4947fee242d7d02fdcc6c` |
| build plan | `292d0ad0b1716aacef84bb6e16c1fe78af3324fb94c23246de2c60c1a02655c5` |
| dependency manifest | `da93a70f46aa7f3df1f50de56ab4918c17175f6d3382209e99ffb257249198f7` |
| initial suite cases | `f027fd4303a7b5d5b3e397f074fd8d20cfdef18392c56687978db247ba382b99` |
| initial runner | `5056de0825d04f5d76702643128e68a649eef1f0fee00a04b392c1d2848a3662` |
| focused suite cases | `3e28dc60f7d4620ac88e90937552973757b6da5679dfe4cc394f62d508a70b56` |
| focused runner | `8371c8c3c8d49a53aa8c9f1f004f789b534c7f76ff0a4e83c64b8434beec90aa` |
| Same System ELF | `158b4bac1e92607c0379cf865c956c985adbad230a4f32f2e2047d138f2d6c54` |

## Primary legal effort path and denials

CPU ns/op are separate A-center and B medians. Percentage ratios below are paired; negative is lower. Each of these cases won 9/9 CPU and phase wall pairs. Denials preserve Busy/Stale results exactly.

| Operation / rows | A CPU ns/op | B CPU ns/op | Paired CPU | A/A CPU noise | Paired phase wall | External CPU | External wall |
|---|---:|---:|---:|---:|---:|---:|---:|
| effort-0 | 706.97 | 196.88 | -70.32% | 27.35% | -70.59% | -69.51% | -59.75% |
| effort-1 | 698.05 | 151.96 | -75.73% | 9.16% | -75.52% | -73.01% | -63.38% |
| effort-10 | 3,801.94 | 165.73 | -95.90% | 7.34% | -95.97% | -93.67% | -92.55% |
| effort-128 | 44,315.06 | 236.96 | -99.40% | 8.78% | -99.43% | -96.58% | -94.50% |
| effort-1000 | 479,813.75 | 172.62 | -99.96% | 36.62% | -99.97% | -98.91% | -98.05% |
| effort-4000 | 1,664,205.37 | 116.38 | -99.99% | 5.47% | -99.99% | -98.94% | -98.64% |
| stale-0 | 914.83 | 288.12 | -75.26% | 5.94% | -75.27% | -69.50% | -60.40% |
| stale-4000 | 2,133,538.73 | 113.91 | -99.99% | 10.80% | -99.99% | -99.19% | -98.90% |
| busy-0 | 593.29 | 58.99 | -91.03% | 17.39% | -91.83% | -86.11% | -82.18% |
| busy-4000 | 2,006,564.06 | 56.76 | -100.00% | 18.11% | -100.00% | -98.94% | -98.60% |
| unknown-0 | 590.22 | 69.36 | -89.21% | 12.98% | -89.25% | -85.70% | -80.45% |
| unknown-4000 | 1,694,952.59 | 55.59 | -100.00% | 10.13% | -100.00% | -98.41% | -97.95% |

At 4000 models the admitted effort validation eliminated full grouping: ~1.664 ms → 0.116 µs CPU in this local fixture only. It does not accelerate the unchanged full config reads, transport, actual Core mutation, or fresh response publication.

## Ordinary controls: original series preserved

| Operation / rows | Paired CPU | A/A CPU noise | CPU wins /9 | Paired phase wall | External CPU | External wall |
|---|---:|---:|---:|---:|---:|---:|
| model-0 | +3.54% | 13.17% | 4/9 | +9.29% | +2.17% | +4.65% |
| model-1 | +1.34% | 23.80% | 4/9 | +0.91% | -0.40% | -2.14% |
| model-10 | -4.48% | 13.27% | 6/9 | -4.75% | -3.84% | -3.38% |
| model-128 | -2.75% | 7.02% | 5/9 | -2.75% | -2.99% | -3.25% |
| model-4000 | -3.22% | 12.33% | 6/9 | -4.00% | -3.32% | -4.81% |
| settings-0 | +10.74% | 13.03% | 4/9 | +10.75% | +11.06% | +7.03% |
| settings-1 | -13.32% | 22.14% | 6/9 | -13.30% | -13.04% | -9.79% |
| settings-10 | -12.58% | 12.04% | 7/9 | -14.27% | -11.53% | -7.49% |
| settings-128 | -3.83% | 19.24% | 5/9 | -2.31% | -4.32% | -0.94% |
| settings-4000 | +3.14% | 16.62% | 3/9 | +4.14% | +2.71% | +3.66% |

The first settings-0 result was adverse uncertainty (CPU +10.74%, external wall +7.03%). Settings-4000 was directionally slower +3–4% with substantial A/A noise. Both retained below and repeated, with model-0 as additional ordinary control.

## Same-ELF focused repeat: 12 balanced triples per case

| Operation / rows | A CPU ns/op | B CPU ns/op | Paired CPU | A/A CPU noise | CPU wins /12 | Paired phase wall | External CPU | External wall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| settings-0 | 1,528.80 | 1,563.92 | +1.07% | 10.13% | 5/12 | -0.66% | -0.36% | +0.88% |
| settings-4000 | 9,363,001.81 | 8,551,424.18 | -9.60% | 14.89% | 8/12 | -10.25% | -10.76% | -12.69% |
| model-0 | 662.62 | 700.86 | +2.20% | 21.14% | 4/12 | +2.10% | +3.15% | -0.08% |

Combined 21 pairs (9 original + 12 focused, normalized per-op; different repeat counts):

| Operation / rows | Paired CPU | A/A CPU noise | CPU wins /21 | B above both / below both | Phase wall | External CPU | External wall |
|---|---:|---:|---:|---:|---:|---:|---:|
| settings-0 | +1.57% | 13.03% | 9/21 | 7 / 9 | -0.25% | +1.25% | +1.80% |
| settings-4000 | -5.48% | 16.62% | 11/21 | 9 / 7 | -6.73% | -4.96% | -6.31% |
| model-0 | +2.95% | 20.56% | 8/21 | 7 / 6 | +2.77% | +2.94% | -0.04% |

The focused repeat did not reproduce the original material settings-0 loss; combined phase/external metrics are all within the sampled A/A variation, 21 CPU above-both=7 vs below-both=9. Settings-4000 reversed direction (not claim of settings speedup); A-center absolute CPU was 6.191 ms first series vs 9.363 ms repeat, indicating load variation. Model-0 paired CPU +2.95% combined vs A/A 20.56%, above both 7/below both 6, external wall near neutral. Missing formal equivalence proof, but no stable material ordinary loss established. Original and repeat ranges are broad and fully retained in raw summaries; not cherry-picked.

## Evidence manifests and remaining gate

| Suite | Timed invocations | Complete SHA-256 | Raw results SHA-256 | Summary SHA-256 |
|---|---:|---|---|---|
| primary | 162 | `3e4bdce8d9133f1148028300ddb6fa38ba88869d4901b4eea04ddf82f2e16c7f` | `bfe69e636fbe5e8579ef2aa5ad0e5985c1880a9a6e025de86b5a1c3ff6cbfe03` | `f1e8f399b3ade388e8d3c1eb1c992719f4286cb2c2fe278f2dfdb4ce4867a5ec` |
| ordinary | 270 | `d8adebbefeb786fc0d00ff9fb208cb126ef37cb5770fb4c98a87400571859c1f` | `c2d91b7d835e5a2a517b6942d06ae8ff348d5b6f51fe3b88abdccefcf2414a3b` | `890243dd5ad12f03021ade0561128ee285a530864519c8d6bb24f6598aa3838e` |
| denials | 162 | `e6994bea7e29a4aab10ea4a7896028c6f14bd7224bc10bc2a1288f311df56084` | `dc973cbf81053f8e846cb4b8f086f1b2ade2f99a0903dfd376f12329817414b3` | `244e8f09c608585b6ca4e41295d8cddb296e01d4784bbcab2452887ddc05eeac` |
| focused-repeat-v1 | 108 | `714e940dce392a7297f6001da8c9a3e9353f41fe38d1d49f8f65b9b142abee59` | `0dd680ccab8434a5282d8aefb842c4542e75748e263eb0ecbf6ad4a08b0a9b3a` | `49506a81ccb9efc504b16dde5bfb55e3e9ac23091efec8bbda7490942cc89e7e` |

Each complete record also commits its manifest/parity SHA and exact ELF SHA; raw result rows commit individual logs. No source/binary changes during all four suites. Focused sampled process RSS/HWM peaks 11,685,888 B, parity HWM21,917,696 B; these are resource guards, not measured memory improvement. Native Desktop test and live paired phone smoke (per-session picker policy, hidden/current/legacy choices, Busy/Stale/permissions, model and effort updates and refresh) remain pending. The local phase GO is not native-product acceptance or whole-app claim.

### Native verification handoff (not executed)

The exact base AGENTS.md blob `2ba36ac814f65b3e47ccbbf346c3a64173addcc7`, BUILDING.md blob `3ab9f5217fcd764760c83f2ff3bbf4cc4f76a040` and scripts/test.py blob `a47538a1f84e718bef008e58294453cd7d3cd6a6` document/route the native test and require synthetic native-window verification. Use a clean isolated checkout at the stated base, strict patch apply with exact pre/post blob checks, no pin/Forge changes, and run from the Desktop checkout root:

```sh
python3 scripts/test.py -p proteus-native --bin proteus-native --locked --jobs 1 -- ui::chat::mobile::options::tests:: --test-threads=1
```

Expected targeted registrations (six at this base with this exact candidate): `only_offered_model_and_effort_choices_leave_desktop`, `grouped_routes_replace_the_model_select_and_keep_effort`, `catalog_without_select_disambiguates_visible_providers_and_bounds_ids`, `hidden_even_if_active_or_last_route_and_never_revived_by_legacy_select`, `same_labels_order_and_efforts_as_desktop_including_stale_clicks`, `effort_update_depends_on_session_choices_not_catalog_groups`. No native results claimed; verify all six rather than accepting a zero-test filter. Verify source/lock hashes again and reverse only this patch in the isolated checkout after the test, if restoring the base. Real paired-phone interaction remains a separate gate.

### Portable raw metric export

`phase-evidence-metrics.csv` SHA-256 `c06afe7e9c2740773c5a3c4b68894ed163e6e5346f0b27bbd4306445b062d33f` contains every one of the 702 timed metric rows in original suite/order. The launcher argv is normalized to CPU, variant, mode, row count and repeats; pair/order index, elapsed/CPU metrics, sampled resource values, expected/result, exit/stop state and raw log SHA-256 are retained. All CSV fields independently matched their original JSONL records; the four original raw JSONL digests above remain unchanged. Private absolute paths and unneeded command/environment fields are not published. The four parity runs are committed by the suite manifests, not counted among the timed metric CSV rows.
