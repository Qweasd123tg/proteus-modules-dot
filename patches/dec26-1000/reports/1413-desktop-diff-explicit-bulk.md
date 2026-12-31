# DOT #1413 — Desktop: explicit bulk-only disclosure pruning

**Accepted for DOT, independent clean product patch.** Original base `640c101dd84a7333fa5d7c69e92f236d7501d243`; exact latest `032b25c6a1210e45c83b0fa44da62b2840ca273e` remote source applicability verified, including unchanged Tween semantics. Tested native semantic old640c cumulative, not new HEAD. Exact product SHA256 `0c63b7f60bfc793c4e047c7d044c0533605cf2ae29ea631b15351873635c784f`, no dependency on prior DOT patches.

Only explicit DiffView bulk calls share a temporary expiry certificate; ordinary per-file source remains byte-identical. 1000 files: 499,500→1 retain predicate checks and 5.325→0.327 ms source phase. Separate reverse click: 1,499,500→2,001 predicates and 15.895→0.352 ms. Ordinary nonbulk no stable loss observed, explicit one-file bulk potential +96 ns wall (real but tiny UI action). 56,332 exact source-phase parity checks. Fresh native semantic 41/41 passed after the stock compile was externally killed and a direct final rustc retry with 64 codegen units succeeded. No comparable stock-codegen or whole-app/GPU/FPS speed claim. Native fixture is test-only evidence, not part of this product patch.

Original measured report below, followed by final native supplement. Internal environment paths omitted; source and raw log hashes are retained. The test/resource log copies in evidence are path-redacted.

# Desktop Diff explicit bulk disclosure — original measured source phase

Clean independent Desktop640c HEAD `640c101dd84a7333fa5d7c69e92f236d7501d243`. Three product paths: disclosure7a23a62a8a59958728650ebd5da6b82a680f2938→e91a93e04ba4c78a1564408f25dba0b60800c9bb, motion/mod7b6f189999384cba8c707edebec9e09f35d86b6e→5f0afe1f27e60db6750af1ff378808bd222ccce7, diff/mod CLEAN HEAD d808d8b0158e7214e883071f840bb6b5047a39e8→ed2649765a0827c4cdccb91d1114bc2754ae529d; patch-id42d906bb166902fe50bc3b137a6bef1dd0531e68. Clean/current forward and isolated reverse PASS, double peer source GO. No dependency on unrelated prefix reuse. Tree scoped out (no demonstrated wide real producer). No app apply, pins, native Cargo, branch or public ABI changes.

Distinct architecture from prior global certificate Prune V1/V2 HOLD: `DisclosureBatch` owns exclusive mutable App borrow only within explicit `DiffView::fold_all`, first record uses literal original ordinary function; subsequent per-call policy, strict 260ms expiry, reversal old-height sample and separate actual new start; earliest lower bound ephemeral, no global field. GPUI `default_global` enqueues observers, flush occurs at `App::update` end; ListState remeasure pure state, contiguous ranges in same order. Drop scope before notify/emit. Shared generic folded mutation preserves exact key/path/owner and ordinary wrapper no new branch. `Toggles`, ordinary `record_toggle`, running, settle source byte-identical. **Codegen not identical in fixture:** optimized `nm -C` emitted `fixture::new::record_toggle` separate symbol at0x2b120, old no separate symbol (inlined). Do not claim compiler output invariant from text. Current Core608f actual commit max1000 headers,512KiB patch; Git worktree page40; real code actual fold range helper extracted. Native test-only artifact has actual DiffView 1000-fold and one-file ordinary retained-header versus one-bulk controls but not built/run; source fixture adapter only injects fixed per-record clock/window state, actual source ordinary+batch+Tween/easing and pinned SharedString/slotmap, actual disclosure_ranges, distinct batch scopes across two fold clicks. No real native renderer, latency-to-present, FPS, PSS or retained-memory claim.

Both separately linked CPU5 System timing and Counting operation fixtures PASS **56,332** exact map keys, len, capacity, from/open/owner/start/reveal/running/motion/ranges/batch scopes. System timing no instrumentation. Counting exact predicate/scan calls, not CPU.

|Scenario|Entries|Events|Old scans|New scans|Old value predicates|New value predicates|
|---|---:|---:|---:|---:|---:|---:|
|one-empty|1|1|1|1|0|0|
|one-active|1|2|2|2|1|1|
|one-expired|1|2|2|2|1|1|
|one-reduced|1|1|1|1|0|0|
|bulk-one|1|1|1|1|0|0|
|fresh-forty|40|40|40|2|780|1|
|forty-reverse|40|80|80|4|2380|81|
|forty-cross|40|80|80|42|2419|1640|
|fresh-thousand|1000|1000|1000|2|499500|1|
|thousand-reverse|1000|2000|2000|4|1499500|2001|
|thousand-cross|1000|2000|2000|1002|1500499|1001000|

Map len/capacity identical in paired snapshots. Fresh/reverse len40 cap56 and len1000 cap1792; cross len41 cap56 System/46 Counting, len1001 cap1732/1733 due host hash seed/tombstones (A/B same seed within each image); ordinary len1 cap3, reduced len0 cap0. Separate scopes imply reverse first old retain and second witness retain each click; no certificate persists across clicks.

System: 9 A/B/A and B/A/A brackets, CPU via `/proc/thread-self/schedstat` and wall Instant. Absolute μs per batch (includes map setup/destruction, not app), old=(A1+A2)/2 per trial, paired median B/old−1, wins and A/A variability. Separately computed medians can disagree with paired ratios. Significant host noise, e.g. 40 fresh trial A2>1s versus A1~0.12s; no selective filtering.

|Scenario|Metric|Events/batch|Old μs|New μs|Paired %|Wins/9|A/A abs median %|Range %|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|one-empty|CPU|1|0.130|0.120|-7.85|5/9|33.32|-33.0..+56.3|
|one-empty|wall|1|0.137|0.129|-5.04|6/9|24.20|-51.2..+67.4|
|one-active|CPU|2|0.249|0.299|-5.86|5/9|13.53|-43.4..+42.5|
|one-active|wall|2|0.250|0.278|-3.23|5/9|11.57|-46.3..+36.4|
|one-expired|CPU|2|0.270|0.300|+5.27|4/9|28.54|-39.1..+55.7|
|one-expired|wall|2|0.293|0.297|-1.74|6/9|29.69|-39.1..+31.9|
|one-reduced|CPU|1|0.071|0.061|+2.80|3/9|66.70|-76.9..+53.1|
|one-reduced|wall|1|0.069|0.061|+6.49|4/9|75.63|-77.5..+59.6|
|bulk-one|CPU|1|0.163|0.227|+12.88|1/9|28.24|-8.1..+116.0|
|bulk-one|wall|1|0.161|0.257|+34.64|2/9|28.71|-3.6..+126.6|
|fresh-forty|CPU|40|19.471|8.008|-51.64|9/9|15.83|-90.6..-22.5|
|fresh-forty|wall|40|19.561|8.085|-50.85|9/9|15.12|-92.1..-24.6|
|forty-reverse|CPU|80|55.321|30.654|-54.21|9/9|32.54|-76.8..-0.5|
|forty-reverse|wall|80|55.318|29.537|-48.95|9/9|32.39|-74.7..-8.7|
|forty-cross|CPU|80|39.232|33.334|-11.44|7/9|23.73|-42.7..+24.9|
|forty-cross|wall|80|40.069|33.400|-15.04|7/9|20.71|-48.5..+32.3|
|fresh-thousand|CPU|1000|5325.148|327.445|-94.05|9/9|6.09|-98.3..-92.5|
|fresh-thousand|wall|1000|5494.981|272.998|-95.21|9/9|9.73|-98.2..-93.1|
|thousand-reverse|CPU|2000|15894.931|351.698|-97.85|9/9|12.23|-98.7..-95.8|
|thousand-reverse|wall|2000|16421.154|469.917|-97.22|9/9|20.16|-98.1..-94.8|
|thousand-cross|CPU|2000|17666.207|13902.463|-23.49|9/9|19.70|-46.5..-3.1|
|thousand-cross|wall|2000|17729.001|13943.215|-26.18|9/9|20.22|-49.8..-2.4|

Decision recommended strict HOLD: strong actual-size phase benefit (fresh1000 5.325→0.327ms CPU, reverse1000 15.895→0.352ms, both9/9; cross1000 17.666→13.902ms9/9), no stable *ordinary non-bulk* regression above A/A noise. However single explicit bulk control CPU163→227ns, paired+12.88% (1/9 wins, A/A28.24%) and wall161→257ns paired+34.64% (2/9 wins, AA28.71%); absolute submicrosecond and noisy but strict all-controls bar not met. Preserve evidence; no tuning, no native acceptance, no numbered patch without coordinator decision.

## Hash manifest
- `candidate.patch` `0c63b7f60bfc793c4e047c7d044c0533605cf2ae29ea631b15351873635c784f`
- `native-fixture.patch` `5fc0f421c42890e4635a867db6dc079ef52f4f98ac8eb7b28d5494646fddfd72`
- `fixture.rs` `4d251406f6dbb2c98295d3844fa3aefc73094a5e7c6fac0d3cd60ec92a420cc9`
- `old_phase.rs` `c12bb1c1f1b1828c872399121ae1e6942a043300c349cc746b33e4ffa57c26f1`
- `new_phase.rs` `c73bf31e2b5b659c19b8fc2d6f642c33a3447c15a614ccbc3b92c903309a93ac`
- `build.sh` `80bd666aa5c45d865863ed8bc1238c22361dd2b70ffc99e30f860d6d9acebf2d`
- `fixture-system` `cc20d1d739f14117b4d6cf97ad7e1bc18ad6b58b0eabe261a74dd9d7bb6c12a7`
- `fixture-counting` `1c20a1f14a6663e5e588120d2393100755c62979508942e6e4046f501c7bcd6d`
- `build-system.log` `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`
- `build-counting.log` `c6db608b63d751b994f2726311e239cc792746f2e92dfad86898d0b2c00a008d`
- `system.log` `93e95d41f255c139a6922dc4d5f0a73efbb0016e74efe6635fbed29bbf06de1a`
- `counting.log` `882660b1a848c7f8e2bb5d46ee82aa0957b1e9dd9aac5f9f9d34d6d3ba6d68ae`

## User-visible single-fold route and conditional native gate

The one-bulk control is **reachable**, not test-only. Sole production `fold_all` callsite in `src/ui/diff/mod.rs:698` is the `fold-diffs` toolbar button, `.when(!compact)` at680, not a `files.len()>1` condition. Compact is `file_in_tab && files.len()==1 && list.is_some()` at400–402. `DiffView::with_viewport:359–389` defaults `file_in_tab=false`; direct `DiffView::new` and `embedded` retain default unless explicitly marked. Render toolbar is unconditional (`:817`). Git selected worktree/file document sets file_in_tab via extension `packages/git/src/document.rs:321,328` and host `fields.rs:387–407`, so *those compact one-file document tabs* hide fold-all. But Git commit aggregate/selected patch path `document.rs:453–489` publishes SharedDiff::literal or diff_owned without file_in_tab; actual user one-file commit exposes button. Embedded chat Diff `src/ui/chat/patch.rs:88–100` (no list, default file_in_tab=false) also exposes, approval `src/ui/chat/requests.rs:640–649` creates ordinary DiffView. Even multi-file view with just one still-folded path can make a single changed-key bulk call. Therefore do not dismiss `bulk-one`; it is a distinct one-click explicit bulk action, not the ordinary per-file header callback `toggle_drawn_file→toggle→change_disclosure`.

Measured source-phase wall medians 161→257ns (absolute +96ns; paired+34.64%, 2/9 wins; host A/A28.71%), CPU163→227ns (+64ns absolute). These are concerning under strict percentage criterion but **submicrosecond and not material to UI click latency**; timing isolated only. Ordinary non-bulk source identical and no stable ordinary loss observed, exact single-bulk operation count unchanged. At 1000 fold, 5.325→0.327ms CPU (about5ms phase removed), separate reversal pair15.895→0.352ms CPU (about15.5ms removed), clear user-reachable operation. Conditional native GO solely to establish semantic correctness and real route, not unconditional acceptance, with single-bulk caveat. No more threshold tuning.

### Native gate plan (not run, coordinator exclusive grant required)

1. Use an isolated exact Desktop checkout (clean HEAD640c or verified cumulative copy with prior accepted changes). Verify 3 source preimages and `measurement_tests` prede67146e. Standalone candidate `0c63b7f6...` and test-only `5fc0f421...` apply/whitespace checks; both use clean HEAD coordinates and forward current cumulative also checked. On a clean HEAD copy verify postimages listed above plus native fixture postdf1b2194ce169f82c922f0eca2bd743a0011c40c, reverse --check, unchanged `Cargo.toml`, lock, repositories pins. For cumulative copy expected diff/mod blob differs because unrelated prefix reuse is already included; preserve that unrelated baseline and verify exact hunks rather than claim clean postblob. Do not apply to shared app checkout.
2. Reuse the same previously verified native toolchain/sysroot/dependency caches and standard headless command, Rust/Cargo1.100.1, CARGO_BUILD_JOBS=1, CARGO_INCREMENTAL=0, test debug=0, locked/offline/no-default-features. Once coordinator grants compiler, compile one test binary: `cargo test --locked --offline --no-default-features -p proteus-native --bin proteus-native --no-run` with known pinned environment/target and CPU slot. Capture exact actual Cargo/rustc invocation and fresh executable hash; no multiple compilers, no app launch, do not change pins/Forge.
3. Run same fresh native executable `--test-threads=1 --nocapture`: exact new `ui::motion::disclosure::tests::batch_clock_matches_the_original_retention_at_every_boundary`, `ui::diff::measurement_tests::bulk_diff_disclosures_keep_all_paths_and_settle_geometry`, `ui::diff::measurement_tests::one_file_ordinary_and_bulk_disclosures_keep_the_same_behavior`. Existing native controls `ui::diff::disclosure_range_tests::fold_all_batches_contiguous_rows_without_invalidating_stable_gaps`, `ui::diff::measurement_tests::stable_diff_geometry_survives_until_a_disclosure_and_after_its_final_frame`, `ui::diff::measurement_tests::retained_file_disclosure_follows_its_path_not_the_old_visible_index`, `ui::motion::disclosure::tests::*` (owned/other owner, per-window policy changes, reversed/settled preview/split rows). Run related diff tests on same binary, no extra Cargo compile; capture pass/fail logs. All native fixtures synthetic, no user sessions. 1000 file test uses actual parsed short headers within512KiB, real DiffView fold_all and scoped ListState via Entity-backed MeasuringRows. One-file test checks real ordinary retained-header and fold_all, exact direction via saturating pre-call sample, final measurement and Off policy. Native fixture does not measure actual click-to-present CPU/FPS; already-linked source benchmarks are phase-only. If test fails, retain failure/blocker and do not publish or silently change product.

### Native fixture V2 test-only extension (not compiled)

Product `0c63b7f6...` unchanged. Prior native fixture `5fc0f421c42890e4635a867db6dc079ef52f4f98ac8eb7b28d5494646fddfd72` preserved as `native-fixture-v1.patch`; superseding staged `native-fixture.patch` SHA `be0bcdbc1b068620f9967fab353b6d2e6cbd9e70ce3822b2033d354f48e9be15`, patch-id `c56f4eef1711621222aeb0331fff34534fb25031`, exact measurement_tests pre `de67146e552e8045661450b65153af308a59dc20` → `b812573dd40337bd9c11ee89e81915c51cefee21`. Clean/current forward and isolated reverse checks PASS; expected native composed post for this test file supersedes earlier df1b2194. No other path changed. Add exact native test `ui::diff::measurement_tests::embedded_bulk_disclosure_emits_once_and_keeps_its_focus_handles` to previous list. Actual two-file `DiffView::embedded` rendering, App window-scoped event subscription observes exactly once per whole collapse/reverse (folded counts 2/0, animated true) after deferred effects; no additional UserChange on empty patch's no-change fold_all (Layout event allowed). Real tracked root focus set on visual Window; root and per-file focus handles retained, actual root remains focused. No claim about physical text selection or copy surviving endpoint, which may differ under old behavior too. All expected, **test unrun**, no compilation.


# Diff-only bulk disclosure: final native semantic verification

Coordinator accepted exact product for DOT publication after the semantic gate, without my publishing/counting it. This supplement supersedes the provisional HOLD / "native test unrun" status in the earlier measured REPORT.md, not its measurements. No update to user application branches, pins, Forge, or public ABI.

## Identity and scope

- Independent original product: `candidate.patch` SHA256 `0c63b7f60bfc793c4e047c7d044c0533605cf2ae29ea631b15351873635c784f`, patch-id `42d906bb166902fe50bc3b137a6bef1dd0531e68`.
- Native test-only fixture V2: `native-fixture.patch` SHA256 `be0bcdbc1b068620f9967fab353b6d2e6cbd9e70ce3822b2033d354f48e9be15`, patch-id `c56f4eef1711621222aeb0331fff34534fb25031`. Supersedes preserved V1 fixture SHA256 `5fc0f421c42890e4635a867db6dc079ef52f4f98ac8eb7b28d5494646fddfd72`, which was not applied/run.
- Tested disposable cumulative Desktop shadow HEAD `640c101dd84a7333fa5d7c69e92f236d7501d243`, pre-change cumulative tracked diff SHA256 `dcaaa2cabb2da8e074185baa97cab231e7c97317ce059f8269eabc0183b46c52`, after exact product + V2 test-only fixture `913c1126598e91f3900228a951f055f1d208757b4abc5d74ef837652c6b87cfe`. Actual existing unrelated prefix reuse remains intact and is not a dependency of the clean product patch.
- Product pre/post blobs: `src/ui/motion/disclosure.rs` 7a23a62a8a59958728650ebd5da6b82a680f2938 → e91a93e04ba4c78a1564408f25dba0b60800c9bb; `src/ui/motion/mod.rs` 7b6f189999384cba8c707edebec9e09f35d86b6e → 5f0afe1f27e60db6750af1ff378808bd222ccce7; `src/ui/diff/mod.rs` clean d808d8b0158e7214e883071f840bb6b5047a39e8 → ed2649765a0827c4cdccb91d1114bc2754ae529d; composed current f88d6c9ad023f27061940aeeb6032aa3ee916b74 → 81ac0d9e7f83275844cdb150229d13eb695c03a9. Test-only `src/ui/diff/measurement_tests.rs` de67146e552e8045661450b65153af308a59dc20 → b812573dd40337bd9c11ee89e81915c51cefee21.
- Peer source applicability separately checked by Render/coordinator on new Desktop upstream main `032b25c6…`, no conflicting product/test changes, vendor Tween unchanged. **No build/test was run on that new upstream main.** This is old640c native semantic evidence plus latest source applicability, not current-main native execution.

## Native build attempts (CPU7, one process, Rust1.100.1)

Exact known `<verified native toolchain env>` SHA256 `0fec2a54d1843c9a325ca6d0d2b49a08901a4bb0dba71948b827a534e964a4f6` toolchain/sysroot exports, Desktop existing target override. CARGO_BUILD_JOBS=1, CARGO_INCREMENTAL=0, test/dev debug0, pinned offline dependencies. First broad build command:

```sh
taskset -c 7 cargo test -vv --locked --offline --no-default-features -p proteus-native --no-run
```

Cancelled (130) after Cargo selected unrelated history_scrollbar example; did not produce candidate main test executable. Preserved initial partial logs.

Corrected exact binary-only attempt with CPATH explicitly unset, all dependencies Fresh and only the final binary test crate Dirty:

```sh
taskset -c 7 cargo test -vv --locked --offline --no-default-features -p proteus-native --bin proteus-native --no-run
```

The verbose final rustc command has 1,474 tokens, exactly equal to prior successful native V5 argv. Stock attempt Cargo exit101 at 385.97s, final rustc signal9/SIGKILL during codegen, no Rust type or linker error, 11 warnings. Child RSS peak3,263,244KiB, last sampled MemAvailable1,435,444KiB and workspace free1,233,476KiB; cgroup memory.events inaccessible/not mounted, not proven OOM, disk exhaustion or specific external kill cause. Prior successful stock V5 run with same argv peak3,352,336KiB; no basis to call it guaranteed safe. Existing old native ELF SHA256 `56c003ff1d7cf1ca4d62d4836bb3e2850854b05f308e05228be39b28d23a6451` (271,491,512B) preserved and **never executed as candidate**.

After exclusive authorization, one direct final-crate retry:

```sh
python -u -B desktop-native-diff-batch-cgu64-replay.py --run
```

Validated exact original Cargo command and all 24 explicit environment assignments, 40 actual `--extern` files (SHA256, size, mtime, total224,396,458B) and 669 distinct `-L` dirs; source diff, manifest/lock/pins, previous ELF and pinned Rust compiler. Reconstructed verified native env script + Desktop target override, CPATH unset, exact captured Cargo assignments override env; full inherited ambient environment on the previous launch was not recorded. No shell eval; argument list directly invoked pinned absolute rustc via `/usr/bin/taskset -c 7`; no Cargo/dependency rebuild. The only three rustc argument deltas: `--out-dir` fresh `<native-test-output>`; `-C extra-filename=-batch-diff-cgu64`; appended stable `-C codegen-units=64`. Existing options, edition2024, src/main.rs, test mode, metadata, opt/debug settings, link arguments, features, OUT_DIR and dependency paths unchanged. Direct rustc success exit0, 402.09s, max child RSS3,205,328KiB, min sampled workspace free933,596KiB, /tmp403,204KiB; no source/old artifact mutations. **Semantic gate with altered codegen only**, not stock compile success, no inference about guaranteed memory benefit or comparable timing from these independent resource samples.

Fresh candidate output:
`<native-test-output>/proteus_native-batch-diff-cgu64`, 271,871,880B, SHA256 `5aa9811621374547852891066a781cb27f12f05926703578a24a8eee656c4b8e`. Verified ELF format, executable, old640c source diff and exact hash before tests; no stale ELF used.

## Actual native tests (same fresh binary, one test thread, CPU7)

From old640c diagnostic source cwd; LD_LIBRARY_PATH empty, CPATH unset, pinned Rust PATH, RUST_BACKTRACE=1. Verified dynamic linkage (ldd, no missing library); no Cargo/test rebuild.

```sh
taskset -c 7 <native-test-output>/proteus_native-batch-diff-cgu64 'ui::diff::' --test-threads=1 --nocapture
taskset -c 7 <native-test-output>/proteus_native-batch-diff-cgu64 'ui::motion::disclosure::tests::' --test-threads=1 --nocapture
```

Both exit0: **32/32 Diff + 9/9 motion/disclosure = 41/41**, no failures/ignored. All four exact new tests appear and pass:

- `ui::diff::measurement_tests::bulk_diff_disclosures_keep_all_paths_and_settle_geometry`: 1000 actual parsed unique file headers within512KiB, real DiffView::fold_all collapse/reverse and path membership, real window and ListState remeasurement via existing Entity-backed MeasuringRows geometry surrogate, final endpoint and no stable invalidation.
- `ui::diff::measurement_tests::one_file_ordinary_and_bulk_disclosures_keep_the_same_behavior`: actual ordinary retained-header path vs single explicit bulk, Full/Off policy, direction/reversal and final ListState invalidation.
- `ui::diff::measurement_tests::embedded_bulk_disclosure_emits_once_and_keeps_its_focus_handles`: actual two-file embedded entity draw in GPUI visual test window, deferred one UserChange per collapse/reverse with animation and final folded count, no extra UserChange for empty/no-change fold, actual window logical FocusId and retained root/per-file handles. Not physical focus routing, keyboard interaction, clipboard, or text selection proof.
- `ui::motion::disclosure::tests::batch_clock_matches_the_original_retention_at_every_boundary`: exact fixed-clock old/new retention and reversal boundary behavior.

Existing native regression controls also pass: contiguous ranges/stable gaps, scroll and retained row paths, stable diff geometry, progressive prefix, raw copy, width, highlighting, per-window motion policy, owner-only frames, disclosure reversal/settled previews/split rows and anchor hold. Synthetic actual host tests, not user workflow timing, real-GPU render benchmarks or FPS proof.

Earlier separate exact source-linked System/Counting parity 56,332 snapshots; fresh1000 value predicates499,500→1, reverse1000 1,499,500→2,001, fresh40 780→1. CPU phase 1000 fresh5.325→0.327ms (paired−94.05%,9/9), reverse15.895→0.352ms (−97.85%,9/9), staggered cross17.666→13.902ms (−23.49%,9/9), 40 fresh19.471→8.008µs (−51.64%,9/9); source-linked isolated timing, not native whole app. True ordinary non-bulk preserves original source and no stable material loss amid A/A variance. Reachable one explicit bulk has potential absolute wall161→257ns (+96ns, paired+34.64% noisy), ordinary non-bulk distinct; openly retained in acceptance. No whole-app CPU/RAM/FPS claim or stock-vs-cgu64 performance comparison.

## Final diagnostic restoration: RESTORE_TEST_DONE

With coordinator's explicit decision, reversed **only** V2 native fixture, product intact. Exact `git apply --reverse --check`, `git apply --reverse native-fixture.patch`. `measurement_tests.rs` b812573d→de67146e, no remaining diff. Retained product above e91a93e0/5f0afe1f/81ac0d9e. Final accepted old640c tracked cumulative diff SHA256 `0a0faff593c8e4f528d4bb21574149aca6b2a93c2defb296a3ce2cc3b48467a5`, exactly pre-reversal excluding test-only file. Other tracked diff outside three product + test paths remains `9ea379987de88b5a79425a892e7e51ee7fb9dc4fecfd7439dc01c50424e81c27`. Tree `src/ui/extensions/declarative/tree.rs` 54a4e302120b373fff8cdace7067f294754594bc unchanged. Sole untracked accepted prefix `src/ui/diff/prefix.rs` 150c11d7d0058f113563638a5ac4eaa9a846cd7a unchanged; manifests/lock/pins b3297c9f/f9bb0e8e/50ff284d unchanged. Test-only forward and product reverse checks PASS. Fresh and prior ELF hashes same after restoration; logs retained.

## Native evidence SHA256

Raw diagnostic artifact names (hashes preserved):
- `desktop-native-diff-batch-v1.log` 0b02c1355ebb7344907e798a0cab8d0cbeed86833a79b2638ca459c1c92eb446
- `desktop-native-diff-batch-v1.resources.log` a68262612bbaf21db62c2f2f978161a7dcec4b86e76516b88d52643a9fa30000
- `desktop-native-diff-batch-v1-bin.log` 4e753422fd45b2e3f6af7fd9f792f7aa2012bec28775edf227e2a74a099a36f7
- `desktop-native-diff-batch-v1-bin.resources.log` 01de9d13e1fd6c59616cb1a9d33bb0a1d327c04cd08bff1ac5940195fc7b832d
- `desktop-native-saved-child-parking-v5.log` d146dc489684014e30c0218583866e3cb7b0e4decccf875899498177bcac05a5 (prior exact-argv control)
- `desktop-native-diff-batch-cgu64-replay.py` 87aaff812dfe0cf2751a3aa5ccb3fa47a6ee2b2fb8efb2dbc8579fa86ed661b4
- `desktop-native-diff-batch-cgu64-replay.json` c674c594b4244fd29a4076a649f6a48c6ec07b0ee74d68a79d16f225e3f38af7
- `desktop-native-diff-batch-cgu64/rustc.log` 90fa708d3b277dd613302fca57bbeb773979855cb0dd4d5e8c6738e80b474b0c
- `desktop-native-diff-batch-cgu64/resources.log` 0bb6921ba02b2822a24803b89b85ff5345d686bc798afc19a35085270817da75
- `desktop-native-diff-batch-cgu64/invocation.json` b88b90e7e22055ff743dbce054f76652b57d9eb29478bb8c6ce7f69e4fc2a033
- `desktop-native-diff-batch-cgu64/native-tests.log` 800e090f77066e3eae80fe30dbae472d9e0d567f3899a2efbdf7f9bc9021bf13

Original measured REPORT.md remains SHA256 `d8c4bf04ef9d64f36657b831056aeb991678f7722fae259516756855a57b6574`; this native supplement records the coordinator's accepted decision and later exact verification, not a replacement or edit to the measured evidence.
