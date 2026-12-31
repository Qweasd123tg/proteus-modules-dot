# Provider status probe: narrow immutable owner snapshot

**GO for the local capture/retention phase; native Desktop and actual provider UI verification remain pending.** This is not a claim of whole-app speed, RAM, provider status latency, device performance, or user prevalence. A fresh source-linked System ELF compared the exact local snapshot ownership operations; no full application, actual provider process, or real credential was invoked.

## Source and invariant

- Desktop clean base `c7b0e3d525535edc74eb17daf7a584e51366251c`, pinned Core `d897559b8649eb3a775c55ee1622443a9131371e`. Only `src/ui/settings/provider_auth.rs`, blob `5e072e1008ea32cb033dcac6676d5f8dbef722ca` → `da682eccd8bfef3be68752438d77cc9f57974e45`. Patch SHA-256 `6b474debac1dbac86c346f0bfce6570cea002eebe2aead522006ddf61f7b1b7a`; patch-id `8656b2445990d70b128ab8775b88daccee146417`. Strict isolated forward/apply/post/reverse/pre, independent source peer GO. No app checkout, pin, manifest, Forge, Core, contract, IPC, or credential changes.
- Actual `SettingsView::render` → `prepare_editors` (`src/ui/settings/editors.rs:412–413`) → `prepare_provider_auth` old 69–109. Old UI owner clones full saved `ConfigBuilderSnapshot` before checking discovery availability; only selected provider config and ordered plugin command/matching export multiplicity are read by status worker. Existing checked provider/generation prevents duplicate probe once discovery is admitted, not a per-frame claim. When discovery is absent clone can repeat on render; no measured frequency.
- New private immutable `ProbeInput` captures one exact selected object and command + count for each original plugin. Still resolves each program once including zero matches and preserves original order and duplicate/inactive matching exports, selected saved config, missing/non-object skip, first verified template and subset check, credential file validation, status arguments/timeout/errors, final Entry and stale-generation cancellation. Worker owns data independently of later profile changes; no persistent cache or permission changes. Selected config is still cloned, not a zero-copy general snapshot; unrelated settings/schema/tool/plugin metadata are never cloned into worker.
- Actual pinned Core `config_builder.rs:54–102,303–339,390–425` projects authored module config and many unrelated settings/catalog/schema entries. Current Modules hook schema `hook/hook-pack/src/config_schema.rs` blob `c5132f286f3a908b05ec0dc3744e862aae90a9f8` allows nonblank multiline `hook.instructions.text` and append/prepend; `lib.rs` blob `b8a101218f0073512f2c43b9bbb13e71aac929bf` lines178–183 checks nonblank text. An unrelated 1 MiB printable configured string is source-shaped and within Core incoming 8MiB JSON cap; actual frequency/turn admission not inferred. No outgoing cap claim.

## Exact fixture and method

Real pinned ConfigBuilderSnapshot and exact source-extracted ProbeInput; baseline is original Option.cloned snapshot. Each fresh process creates one immutable typed input by encode/decode before timing. Timed phase captures and drops one copy every loop (black_box), no concurrent copies or input clone in timer. Target selected small config, one unrelated small model config, three plugin commands and five export records; zero/256/4096/1MiB unrelated hook text. Thus 0 bytes is a no-hook ordinary control, not exhaustive minimal/single-plugin or selected-large control. Old cloning was already linear in all export metadata; new scans all matching export IDs in capture, including unresolved plugins, but foreground no longer deep clones their metadata. Large selected configurations still cloned; no universal CPU claim.

Rust 1.100.1, optimized `-O -Ccodegen-units=1`, cached pinned dependencies, single System allocator image. CPU8 fixed, 9 rotating A/A+B triples per case, B evenly occupies all three positions. Phase CPU from rustix ThreadCPUTime, phase wall and external process CPU/wall. Ratio = median of per-triple B / mean(A0,A1), A/A noise = median max(A0,A1)/min(A0,A1). All 108 timed + 135 memory invocations and 2 parity runs (36 exact comparisons each) exited zero; every source/plan/binary/direct dependency/manifest/log/rotation/summary independently verified. Fixture tests exact projected input parity, not full native worker behavior. Parity output actual typed JSON bytes: 1211, 1529, 5369, 1049849 in the four sizes after selected config removed in parity loop.

| Artifact | SHA-256 |
|---|---|
| candidate | `6b474debac1dbac86c346f0bfce6570cea002eebe2aead522006ddf61f7b1b7a` |
| source extractor | `ba24bb57aa7a1578174259b955e8e2eb58a0850ea4ce74e319c95dbdc87f8057` |
| ProbeInput source slice | `a26d689eee8bd0d314fb49f4747a6ccc2e226819c4a61ce96b0faa8910c0e55a` |
| fixture | `01809ffd96d4b1190be0dc041b10b29f85f374c70f174dd91ec6ba9fe0f2cfd4` |
| source/build plan | `75b784a9c1ad48dee156493ba42569dd78d09af74902f1527aa0cd2ff6118ac3` |
| dependency manifest | `938b78b24c0aa850b5393d5691afee4296e8b2255eb6dca8236e94a6c28f5213` |
| runner | `78effbee19712d339bf1fd7aa41882ae6d834815d3c68641809d9084795252f5` |
| cases | `1183c22accc5e61e34f421b6900c00027e0d31fbc67a55861f62f1fbe93a0c07` |
| System ELF | `8e971e818522d7bd0ee13361eb9f13741b927745794c15ff67196456ddb2f1cc` |
| Build complete record | `835fc011dade52a40a87dcfd2cdd7ec276d99d12c16d9c3587a017532f1c63de` |

Fresh link exit0, 39.132 s, child max RSS 359,780 KiB, ELF 2,356,120 B. Build/sample RSS are resource diagnostics, not application RAM savings.

## Capture + drop time

| Unrelated text | A CPU µs/op | B CPU µs/op | Paired CPU | A/A CPU noise | Phase wall | External CPU | External wall |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 B | 2.739 | 0.637 | -76.73% | 28.92% | -76.74% | -75.64% | -68.03% |
| 256 B | 3.276 | 0.656 | -80.52% | 12.49% | -80.52% | -79.81% | -73.14% |
| 4,096 B | 3.398 | 0.871 | -72.53% | 34.04% | -72.55% | -70.12% | -67.34% |
| 1,048,576 B | 50.853 | 0.583 | -98.85% | 13.69% | -98.86% | -95.01% | -92.07% |

All 4 cases: B below both A controls in all 9/9 CPU, phase wall, external CPU and wall pairs. The 1 MiB local capture saves approximately 50 µs CPU; status process launch/execution and all full config reads are unchanged. Ordinary no-hook time improves substantially in this fixture; no material adverse ordinary result observed.

## Fresh process retained memory phase

Memory mode constructs source once, reads `/proc/self/smaps_rollup` Pss_Anon and `/proc/self/status` VmHWM, then holds one or four independently captured objects and samples again. Old verifies each unrelated hook string has exact length and a distinct pointer, including from source; B type cannot contain it and retains selected config. Retained Pss_Anon and within-process delta (retained − source baseline) are separately summarized. Four identical target captures are a synthetic ownership-overlap demonstration, not actual four same-provider probes in one generation (checked prevents that). Distinct provider tabs or generations can analogously overlap if they keep same unrelated snapshot payload, not observed or assumed. Each one-capture result represents local eligible operation.

| Unrelated text × copies | Logical unrelated bytes A/B | PssAnon baseline A/B KiB | Retained PssAnon A/B KiB | Within-process delta A/B KiB | Paired delta B−A KiB | VmHWM A/B KiB |
|---|---:|---:|---:|---:|---:|---:|
| 0 B ×1 | 0/0 | 164/168 | 168/172 | 4/4 | 0 | 1,834/1,836 |
| 0 B ×4 | 0/0 | 166/164 | 182/168 | 16/4 | -12 | 1,850/1,836 |
| 4,096 B ×4 | 16,384/0 | 186/188 | 214/188 | 28/0 | -28 | 1,906/1,852 |
| 1,048,576 B ×1 | 1,048,576/0 | 1,192/1,192 | 2,220/1,196 | 1,028/4 | -1,024 | 4,892/4,892 |
| 1,048,576 B ×4 | 4,194,304/0 | 1,192/1,196 | 5,308/1,200 | 4,116/4 | -4,112 | 7,008/4,892 |

0×1 retained totals differ ~4 KiB because of starting PssAnon page variation, while all nine within-process deltas exactly 4→4KiB. 0×4 all nine deltas 16→4KiB; 4KiB×4 all nine 28→0KiB. For one 1MiB probe all nine delta pairs exactly 1028→4KiB (−1024KiB); four-copy synthetic 4116→4KiB (−4112KiB), removing 4,194,304 logical unrelated bytes. Source string remains held in both. VmHWM is monotonic process high-water including prior source JSON encode/decode, not current retained memory: single 1MiB HWM unchanged (4892KiB medians), four-copy paired HWM decreases 2116KiB. External polled RSS guard misses very short memory runs; internal Pss_Anon/VmHWM measurements are relevant phase evidence. No whole-app PSS or RAM claim.

## Complete evidence and pending native gate

| Suite | Timed/retention processes | Complete SHA-256 | Raw JSONL SHA-256 | Summary SHA-256 |
|---|---:|---|---|---|
| time | 108 | `9b4bee90172d6c81d57de633355f596b314a3887eb974d7dfe42fa19c71028c8` | `86a25cddb8a9a57707372b852c136192c31aa0c3b09657d08638d76d19c33099` | `1d7148a49f7166b87f25b05584d75f05b201e8622a09a358330c06af0475d290` |
| memory | 135 | `27a6288acb137b9d0312b7d54332df58c1db406479732cbf75be3c025821a168` | `0fd8f10563f9c9a71f46e975bbfa412fe8a9c3bf104ff9c1362e94d6b222dbfb` | `9b4223150789370a01d096c372c05861623a5328264261e6e19479bbec9b6170` |

Each complete record commits the manifest/parity digests and binary SHA; raw rows commit each individual log. Time and memory parity log SHA-256 identical `b7b71dd2a70f8c48466f4ac5a269e06fe92b1113a7b4971e9041a161b334378d`. Portable `phase-evidence-metrics.csv` SHA-256 `c57ba769704da0c63298da4198c317b91a5166ca90de0b0cc4ef107852b22684` retains all 243 measured records in original order, argv normalized via CPU/mode/bytes/count/variant, all measured columns and individual log hashes. All fields independently matched original JSONL; no private absolute paths published, original digests remain above. Parity separate from metrics CSV.

Exact base AGENTS.md `2ba36ac814f65b3e47ccbbf346c3a64173addcc7`, BUILDING.md `3ab9f5217fcd764760c83f2ff3bbf4cc4f76a040` and scripts/test.py `a47538a1f84e718bef008e58294453cd7d3cd6a6` require targeted native synthetic verification. In an isolated checkout at exact base, strict patch apply and verify pre/post blob and unchanged lock, then from Desktop checkout root (not run here):

```sh
python3 scripts/test.py -p proteus-native --bin proteus-native --locked --jobs 1 -- ui::settings::provider_auth::tests:: --test-threads=1
```

Four expected registrations, verify no zero-test filter: `probe_capture_owns_only_selected_config_and_ordered_command_multiplicities`, `projected_probe_preserves_duplicate_status_order_template_and_generation`, `module_login_uses_its_metadata_and_exact_configured_file_then_checks_status`, `cancellation_never_starts_the_module`. Native worker tests use only synthetic temporary modules; no real credentials. Verify exact source/lock after and reverse only this isolated patch if restoring base. Actual settings provider navigation/status in a synthetic native window and changed profile/session generation still separately required. Local phase GO is not native product acceptance.
