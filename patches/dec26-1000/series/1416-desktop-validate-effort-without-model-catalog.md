# #1416 — Desktop: validate reasoning effort from its own session choices

**Gate: local phase gain and hosted native semantic verification PASS.** The accepted scope is the Desktop application-local validation path, not phone transport, full catalog reads, HTTP mutation, renderer speed, or whole-application RAM.

## Baseline and exact patch

- Repository: `Proteus-harness/Proteus-desktop`; measured source base `c7b0e3d525535edc74eb17daf7a584e51366251c`; native and current compatible Desktop main `d8be13bd603ce4307ec108d38172403882690790`.
- Source: [DOT draft #3227](https://github.com/Qweasd123tg/proteus-modules-dot/pull/3227), immutable head `2640759bc225d20219f0e4b6cbff74f9f306dfd9`. Exact `candidate.patch`: 14,053 bytes, SHA-256 `2dab94114f7b5dc1e3df584e06b14fdfb8896cd8db77efc729603d2d6f5cd8d7`, Git blob `2250221fbd1346a1fbe7de9917b7b8c2e2f03e3f`, stable patch-id `bc3d867f76d46a063c3ce98808e848844edb02f3`.
- `src/ui/chat/mobile/options.rs`: `7eb55f83f184c528fcba0360b0abcb55567d6724` → `af1159129eddcd26d09a7cdce31ed70c0b888946`; `src/ui/chat/mobile/options/tests.rs`: `fe739848ad1d8daf10fb16289dcaa7f95dcdfe42` → `3ad09e6f5346ae4343b800145fa199094aee064f`. Both exact preimages independently rechecked at current d8 main.
- No prerequisite patch, public contract/wire/authority/cache alteration, Core/IPC/Forge/vendor/pin change, or modification to Desktop main. Native verification composed this with three disjoint draft patches; phase measurements were standalone.

Previously an effort change, a stale/unknown option, or a busy session eagerly built the full grouped/sorted model Menu. The patch validates effort using the active session select and the addressed window's current policy, without presentation-only model grouping. Ordinary model selection still constructs the same Menu. Busy precedence, stale/blocked checks, exact choice identity and deduplication, hidden efforts, unset sentinel, model route visibility, fresh config/policy reads, permit check, mutation and refresh ordering are retained.

## Measured local validation phase

One optimized source-linked Rust 1.100.1/System binary, pinned actual typed DTOs, one held config per invocation, no per-iteration config clone, thread CPU clock, consumed/dropped results. All 702 timed invocations across primary/ordinary/denial/focused suites and four parity runs of 198 checks exited zero. Independent recomputation from the published CSV confirms 25 case groups, balanced B position in every case, all expected results and all reported medians. A paired percentage uses the median of B/((A0+A1)/2), with A/A spread measured separately.

| Admitted effort validation | CPU A | CPU B | Paired CPU change | Wins |
|---|---:|---:|---:|---:|
| 0 model rows | 707 ns | 197 ns | −70.32% | 9/9 |
| 10 model rows | 3.802 µs | 0.166 µs | −95.90% | 9/9 |
| 128 model rows | 44.315 µs | 0.237 µs | −99.40% | 9/9 |
| 1,000 model rows | 479.814 µs | 0.173 µs | −99.96% | 9/9 |
| 4,000 model rows | 1.664 ms | 0.116 µs | −99.99% | 9/9 |

For 4,000 rows, paired external CPU/wall also fall 98.94%/98.64% in this isolated process fixture. All stale/busy/unknown cases win 9/9 CPU and phase wall pairs; 4,000-row denial CPU falls respectively from 2.134/2.007/1.695 ms to 114/57/56 ns. No network, Core mutation, or end-to-end phone action is timed. The legal large typed catalog shape is bounded by producer/IPC frames under the pinned contract, not a row cap; the 4,000-row fixture is a conditional local validation shape (5,068,935-byte full typed config). Its entire Options response need not be accepted by the phone's separate reply cap; no claims about real frequency or full-app acceleration.

The ten ordinary model/settings controls were preserved. Initial empty settings CPU +10.74% was repeated on the same ELF (+1.07%, A/A +10.13%); pooled 21 balanced pairs +1.57%, A/A 13.03%, 7 B above both baselines vs 9 below both, external wall +1.80%. Pooled empty model CPU +2.95% with A/A 20.56% and external wall −0.04%; pooled 4,000-row settings CPU −5.48% with A/A 16.62%. No stable material ordinary regression established, not proof of zero regression. The original adverse samples remain in the published data.

## Native semantic gate, exact current source

[Hosted run 53036439957](https://github.com/Qweasd123tg/proteus-modules-dot/actions/runs/53036439957/job/164225139221), job `164225139221`, Ubuntu 24.04.5, Rust/Cargo 1.100.1: completed **success**. Exact immutable effort patch fetch checked size/SHA/Git blob, with all composed source/lock/manifest pre/post checks and final strict reverse restoration. Fresh no-default-feature unoptimized native binary was linked in 36m58s with exit zero; `profile.test=true`, `fresh=false`, ELF 270,995,568 bytes SHA-256 `9a451692003bb0344d00cd44b1ed543bfe6a5719c51c183aa4459cdea8d7d31b`. No missing dynamic library. 1,922 actual test registrations, **40 selected exact tests passed, 0 failed, 0 ignored**. This is not a run of the entire registry.

The effort group independently verified **6/6 PASS** (0.09 s):

- `catalog_without_select_disambiguates_visible_providers_and_bounds_ids`
- `effort_update_depends_on_session_choices_not_catalog_groups`
- `grouped_routes_replace_the_model_select_and_keep_effort`
- `hidden_even_if_active_or_last_route_and_never_revived_by_legacy_select`
- `only_offered_model_and_effort_choices_leave_desktop`
- `same_labels_order_and_efforts_as_desktop_including_stale_clicks`

The raw 765-byte effort stdout was reconstructed from the actual job log and independently matches SHA-256 `fe4cfa6c9f68a69a607cf62356c74cb3a332872ffde1d06b41c2697a42839f44`; stderr is empty (SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`). Final actual receipt: base d8be13bd, exact ELF hash, 40 exact pass, restored clean. Current Desktop main independently resolves to precisely this base.

Reproduction from a clean isolated Desktop checkout, after exact candidate apply and lock checks (same package/test filter; no permission or system-security changes):

```sh
python3 scripts/test.py -p proteus-native --bin proteus-native --no-default-features --locked --jobs 1 -- ui::chat::mobile::options::tests:: --test-threads=1
```

The hosted job used the same wrapper with `--no-run --message-format=json-render-diagnostics`, then directly ran the fresh ELF and verified every exact name. Live paired-phone UI/device exercise and full application release CPU/PSS/FPS remain separate, unmeasured gates.

## Reproducibility evidence

The original immutable [phase report](https://github.com/Qweasd123tg/proteus-modules-dot/blob/2640759bc225d20219f0e4b6cbff74f9f306dfd9/research/architecture-500/findings/20261231-desktop-phone-effort-phase-go/PHASE-EVIDENCE.md) and [all 702 metric rows](https://github.com/Qweasd123tg/proteus-modules-dot/blob/2640759bc225d20219f0e4b6cbff74f9f306dfd9/research/architecture-500/findings/20261231-desktop-phone-effort-phase-go/phase-evidence-metrics.csv) preserve methodology, primary results, every ordinary/repeat/denial control, and original source/runner/summary/raw-log digests. Independently recomputed CSV SHA-256 `c06afe7e9c2740773c5a3c4b68894ed163e6e5346f0b27bbd4306445b062d33f` (135,430 bytes). The exact six published source/fixture/extraction files match the phase report's hashes; no original phase numbers were replaced by hosted debug test timings.
