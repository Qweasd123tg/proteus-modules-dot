# DOT #1417 — Desktop: capture only the selected provider's authentication inputs

**Phase GO + targeted native GO.** Proposed numbered acceptance of immutable [PR #3228](https://github.com/Qweasd123tg/proteus-modules-dot/pull/3228); this report does not itself merge the PR or alter Desktop. No whole-app RAM, provider subprocess latency, live provider window, credential, device or GPU performance claim.

## Source and contract

- Phase base: Desktop `c7b0e3d525535edc74eb17daf7a584e51366251c`. Native base and current Desktop main at verification: `d8be13bd603ce4307ec108d38172403882690790`. Pinned Core contract: `d897559b8649eb3a775c55ee1622443a9131371e`.
- Single product path `src/ui/settings/provider_auth.rs`. Exact patch 17,503 B, SHA-256 `6b474debac1dbac86c346f0bfce6570cea002eebe2aead522006ddf61f7b1b7a`, patch-id `8656b2445990d70b128ab8775b88daccee146417`. PR immutable head `e9bb1d10a2b0458ef0293bac1a827af28c7b48d5`; patch Git blob `e4e10f24971daa79eb65ab803938586e48aa5cc2`.
- At d8be, exact seven hunks independently applied in memory: 17,343 B, Git blob `5e072e1008ea32cb033dcac6676d5f8dbef722ca`, SHA-256 `744c8434cadc221f4a65ead97b12c8f5bf9ba41af84872bd99c9e9c4f079da01` → 25,930 B, Git blob `da682eccd8bfef3be68752438d77cc9f57974e45`, SHA-256 `f8a44c9aaf54b204b197bcb23b157b01ab268e683a63403830d03e9fea7f75af`. No rebase or changed implementation needed.
- The UI formerly cloned the entire saved `ConfigBuilderSnapshot` for a background provider status probe. Private `ProbeInput` captures only the selected provider's config object and original ordered plugin commands with matching export counts. All unrelated settings/schema/catalog data remain on the existing UI owner. Preserve duplicate/inactive matching exports, program resolution order including zero matches, missing or invalid config handling, verified template subset, credential-file validation, subprocess arguments/status/errors, stale generation acceptance and cancellation. Selected config still cloned; no new authority, pin, contract, protocol or credential changes.
- Actual hook instructions schema accepts nonblank multiline text. A synthetic 1 MiB unrelated configured instruction is legal-shaped within the pinned Core incoming JSON cap; frequency in users' settings is unknown. The old clone can recur before discovery is available; the checked-provider/generation guard prevents claiming it runs on every frame after discovery.

## Matched local capture/drop phase (not a native timing benchmark)

Fresh optimized System-allocator source-linked Rust 1.100.1 fixture, real pinned snapshot types, exact production `ProbeInput`. Source typed encode/decode outside the timer. 9 rotating A0/A1/B triples per case: A shown as median of pair-mean A0/A1, B as median of B, percentage as median of per-triple ratios. All 108 timing + 135 retention records exited zero; independent reaggregation of the immutable 243-row CSV reproduced the phase report. Two parity runs of 36 exact comparisons each.

| Unrelated hook text | CPU A → B, µs/capture | Paired CPU | A/A CPU noise |
|---:|---:|---:|---:|
| 0 B | 2.739 → 0.637 | −76.73% | 28.92% |
| 256 B | 3.276 → 0.656 | −80.52% | 12.49% |
| 4 KiB | 3.398 → 0.871 | −72.53% | 34.04% |
| 1 MiB | 50.853 → 0.583 | −98.85% | 13.69% |

In every case B was below both A controls in all nine CPU, phase wall, external CPU and external wall comparisons. At 1 MiB paired phase wall −98.86%, external CPU −95.01%, external wall −92.07%. The local saving is about 50 µs CPU per eligible capture, not a speedup of authentication or render frames. The no-hook control is a small ordinary selected config and three plugins/five exports; no large selected-config or exhaustive application claim.

| Fresh retained owner(s) | Added Pss_Anon A → B (KiB) |
|---|---:|
| No unrelated text ×1 | 4 → 4 |
| No unrelated text ×4 | 16 → 4 |
| 4 KiB unrelated text ×4 | 28 → 0 |
| 1 MiB unrelated text ×1 | 1,028 → 4 |
| 1 MiB unrelated text ×4 | 4,116 → 4 |

All nine within-process delta pairs for the one-copy 1 MiB case were exactly 1,028 → 4 KiB (−1,024 KiB); retained total 2,220 → 1,196 KiB after the same 1,192 KiB source baseline. Four simultaneously held synthetic captures removed 4,194,304 logical unrelated bytes and 4,112 KiB paired delta; **not** four real same-provider probes or application memory. Source text remains held. Single-copy 1 MiB VmHWM stayed 4,892 KiB; cumulative high-water includes earlier fixture construction and is not retained PSS.

Immutable [phase evidence and controls](https://github.com/Qweasd123tg/proteus-modules-dot/blob/e9bb1d10a2b0458ef0293bac1a827af28c7b48d5/research/architecture-500/findings/20261231-desktop-provider-auth-phase-go/PHASE-EVIDENCE.md) and [243-row CSV](https://github.com/Qweasd123tg/proteus-modules-dot/blob/e9bb1d10a2b0458ef0293bac1a827af28c7b48d5/research/architecture-500/findings/20261231-desktop-provider-auth-phase-go/phase-evidence-metrics.csv). All six immutable PR file identities independently rehashed: source-linked fixture `01809ffd96d4b1190be0dc041b10b29f85f374c70f174dd91ec6ba9fe0f2cfd4`, exact ProbeInput slice `a26d689eee8bd0d314fb49f4747a6ccc2e226819c4a61ce96b0faa8910c0e55a`, CSV `c57ba769704da0c63298da4198c317b91a5166ca90de0b0cc4ef107852b22684`. Historical System phase ELF `8e971e818522d7bd0ee13361eb9f13741b927745794c15ff67196456ddb2f1cc`. Original raw timing JSONL `86a25cddb8a9a57707372b852c136192c31aa0c3b09657d08638d76d19c33099`, retention JSONL `0fd8f10563f9c9a71f46e975bbfa412fe8a9c3bf104ff9c1362e94d6b222dbfb`, parity `b7b71dd2a70f8c48466f4ac5a269e06fe92b1113a7b4971e9041a161b334378d`. The CSV was read and verified again here; the historical raw JSONL is committed by its earlier report, not newly reconstructed or rerun.

## Fresh hosted native semantic gate

[GitHub Actions run 53036439957, job 164225139221](https://github.com/Qweasd123tg/proteus-modules-dot/actions/runs/53036439957/job/164225139221), success, Ubuntu 24.04 x86_64, official Rust 1.100.1 commit `20ddd01716a87c0fcf06ae4752d85a4abc15bcdf`. Verified exact d8be and four independent candidate refs, patch SHA/Git blobs, source pre/post hashes, unchanged lock/manifests, contract checkout, fresh test artifact and exact mandatory registrations. Native composition also includes PRs #3221/#3227/#3229; five source files disjoint. Serial fresh test build:

```sh
python3 -B scripts/test.py -p proteus-native --bin proteus-native --no-default-features --locked --jobs 1 --no-run --message-format=json-render-diagnostics
```

Native test ELF (fresh=false in Cargo artifact freshness field means newly built, test profile=true), 270,995,568 B, SHA-256 `9a451692003bb0344d00cd44b1ed543bfe6a5719c51c183aa4459cdea8d7d31b`. Cargo.lock SHA-256 `e34977e464854e86e78b91e4e5fef7c0ac5abcde0c9a5a0de0ff59f9b90a9b96`; native build JSONL `092de9823d7ec384f696f43865c712a1dc591b508f479faca819029c543512f6`.

All four exact `ui::settings::provider_auth::tests::` registered and passed, 0 failed/ignored, 0.53 s test group, 1,918 filtered out:
- `cancellation_never_starts_the_module`
- `module_login_uses_its_metadata_and_exact_configured_file_then_checks_status`
- `probe_capture_owns_only_selected_config_and_ordered_command_multiplicities`
- `projected_probe_preserves_duplicate_status_order_template_and_generation`

Auth stdout 569 B, SHA-256 `ace9884ecbbf87ab198538dc7e9ae1b7027f26fe240cbf71a810fb8ef1b10eef` (reconstructed from timestamped public receipt and matched digest), stderr empty. Whole hosted **targeted composition** 40 passed, 0 failed, 0 ignored, exact named set; not all Desktop tests. Final receipt verifies same ELF, source post hashes, reverse all four patches, restored clean d8be and unchanged current main. No app branch was edited. Tests exercise synthetic temporary modules/credentials, not actual user's configured provider or settings window.

Remaining: live provider settings window and profile switch behavior, actual provider latency and full application cold/warm memory. No published claim beyond the measured local capture/retention phase and targeted native semantics.
