# DOT #1412 — TUI: batch uniform title draw records

**Accepted with scoped evidence.** Base `ce0fb189766649bf7780018b6e11c98e517b1fb9`; independent, three source files, no prior patch prerequisite. Exact patch SHA256 `0a4f980a716c8b7ed04bd2cfbb09d70e61422c4144f65916a64dfa1eb7ad0b05`. One native text command for a uniform resting printable ASCII title, old per-glyph path for every other case. Default title paint 2.02–2.73 µs → 0.35 µs, command bytes 1232 → 96; synthetic 32-title phase 67.75–69.51 → 2.04 ms/240 frames. Isolated native parity 10/10, 484 full-cell comparisons; 432+108 timing runs. Fresh integration build 31/33 selected tests passed, both failures identically reproduced on exact original executable; no newly observed failures. Empty-title wall timing uncertain; no stable material fallback CPU regression demonstrated, not universal no-regression. No whole-app/FPS/RSS claim.

The following detailed reports were sanitized only to omit private environment paths; original evidence hashes are retained.

# TUI profile-led uniform title paint record batching

**Status:** exact source GO + isolated native parity PASS + strong admitted-route paint/whole-headless work reduction; integrated product validation finished (see below). DOT #1412; no application branch edit. Short ordinary/fallback timing contains substantial A/A noise and does not establish strict no-regression everywhere; longer same-artifact controls performed (see below). No whole-app/release/Desktop/GPU/FPS/PSS claim.

## Exact source, actual route, independence

- App base HEAD `ce0fb189766649bf7780018b6e11c98e517b1fb9`, cumulative checkout `isolated cumulative TUI checkout`; previously accepted source composition through #1406. Candidate `1412-tui-uniform-title-records.patch` SHA256 `0a4f980a716c8b7ed04bd2cfbb09d70e61422c4144f65916a64dfa1eb7ad0b05`, stable patch-id `add2ca2ae7233bea9803f6157a12e1c5001f8829`. Final test-only controls after peer source GO on prior formatted SHA bd4fb285; production identical. `git apply --check` worktree and `git apply --cached --check` baseline index pass. All three preimages are **identical to HEAD**, target-only `git diff --binary` zero bytes: no previous DOT patch prerequisite. No pin/manifests/ABI/native OpenTUI change.

|Path under packages/cli-rs/crates/tui/src/tabs/|HEAD/current SHA256|Candidate SHA256|
|---|---|---|
|marquee.rs|3c33c45833b3cc2d9a24b460c935b6fb8bc2955171d326829865de6a8778722a|b8c06113f69d835d0d4f278347d330b2a4dc74cace30b3f20beebd03a99ea780|
|strip.rs|51555c3a2a7868f990ada3caabf6e7fb29a7413fed8e99bc661923a50e1160b5|d226c0426bc6f5cd9c3ad4a9739ade796b770a03dc784226c301852a2032a8ec|
|rail.rs|497285ef11c133b80dc25bc180cb20e8a35aac768a5da33a54675f605bf6e907|aa8f9385db15f1039c194f046187613210d05eab22013c70702d4e13eb4bb6cd|

- Actual current `perf::stream` diagnostic source and artifact in [published TUI profiling report](../../../research/architecture-500/profiles/tui-native-diagnostic-20261231/REPORT.md) SHA5b6e4b368b7150e71afa79f8fc7704f79802de6ebc0484626465ba5bb65f67b7: normal synthetic headless stream 22,507 events, unoptimized diagnostic CPU 51.594s, and **separate** allocation-frequency sample `stream-sites256-stream/run.log` SHA d6c1498a… found `tabs::paint::draw_chars` via `Recorder::push` 4.3% of reported Rust allocation sample frequency (not bytes/CPU); `Strip::paint`→Recorder 2.4% separately. Session title in exact `perf.rs::Server::session` is `A long session` (14 printable ASCII), active busy selected tab no glow (status busy suppresses unread glow; attention absent fixture), normal strip tab width22–32, no clipping/fade needed. Real product current Title::draw does one `Painter::text` UTF-8 record per glyph including identical styles. No synthetic-only hypothetical call path.
- `draw_uniform` admits only `Parts::Resting`, `!self.fades`, printable ASCII space or graphic, `len>1`; one borrowed `Painter::text` same constant color and bold attribute. Three actual caller sites: strip and rail title choose outer dynamic glow vs uniform branch; rail detail constant color. Dynamic glow tint/index unchanged, original `draw` / `draw_chars` fallback for fade, scrolling, Unicode, controls, empty/single. No persistent state/cache, no extra retained title ownership, no skipped actual paint/animations/callbacks. Unicode clusters and color blend semantics of `PaintCell` intentionally not substituted; same native text op.
- Source structural command bytes: pinned generated.rs `ot_scene_record_draw` header32 B + `ot_buffer_draw_text_record`48 B (`ot_buffer_draw_header`16 B) + text bytes, `Recorder::push` rounds to8. For exact fixture14 chars old14×align8(80+1)=1232 B vs new align8(80+14)=96 B (−92.21%), one vs14 title records. This is command byte/record count, excludes slot/clip; not allocated or retained heap, not native malloc/RSS. No quote of earlier erroneous 40B text record calculation.

## Isolated native parity and timing provenance

- Rust1.100.1 `rustc --edition=2024 -O -C codegen-units=1 --test` with existing exact fresh pinned test-profile OpenTUI0.9.15 rlib (SHA771ce1814be9933c8c9e268daf89bb8cb0cd444543d9b100c54c2e9ee738c755), opencode-ui (SHA b2bdeacc4defca1a60cce504b7552f6425aba416a4091d4af4a2afeefb5e10f7), unicode-width0.2.3 SHA90451006ec5f7b8db1d8b4ad1c2be36be22f54e123406356cb264bf5ec242d42 and memchr2.8.3 SHA2f30764f15307b5023f93f0d53e8891917e973af6591a8dd241a70cc631e1acc. Source-linked both old/new complete marquee modules + exact shared paint/fade/width/glow functions; actual native `Painter` and full Capture semantics; base/candidate wrappers reproduce actual caller branch. This is optimized TUI title source with pinned existing test-profile renderer libs, not fully optimized release TUI.
- Fresh same-image test artifact `linked` SHA0ff4faad6882b2b626d7710915165e08d187940ffefe42223a531d8d21b75756, exit0 no diagnostics, ldd no missing; 43 MiB. Native parity 10 passed and one ignored (timing) in0.10s. 484 full-cell Capture comparisons (11 texts ×11 width/scroll/position/clip combinations ×2 opacity ×2 style), including visible partial overwrite of underlying wide glyph tail, explicit clip, negative/right position, width0/2/4/5/24, all-spaces/empty/single, plain/Unicode/combining/emoji/C0, bold and semitransparent foreground, nonuniform underlying background. Native direct-dispatch parity 16 scenarios includes dynamic glow/faded/scrolling/ordinary/multi-row, TestApp verify default. Existing marquee tests copied in both modules 8/8 pass. Complete Eq includes glyph, FG, BG, style attributes (not just text or digest).
- System allocator default; no global allocation counter. 16 scenarios ×9 paired rotating A0/A1/B fresh processes CPU8 (432 runs) exit0, each exact fixture timing asserts paint callback count; each scenario screen digest stable across all fresh processes. TestApp::present(false capture) timed loop; TestApp verification intentionally off for timing, enabled native parity. Each frame changes foreground by 1 channel to request actual work. Warm20 untimed frames; measured1200 frames for 1 title, 240 for 32 titles. Measured callback includes actual title projection/paint recording and timing overhead, excludes native playback; full present wall includes native frame assembly/presentation and headless harness. Child CPU includes process initialization, warmup and final capture; not precise phase CPU. System timing no memory/alloc estimate. `wide32` is synthetic 32 wide titles; not claimed default rail count/whole app.

## Timing results

Absolute paint medians are nanoseconds/title (phase totals divided by measured calls). Full present wall and process CPU total ms. A/A and B/A are median *per-pair* ratios, not necessarily ratios of independent medians. B wins are 9 pairs vs each A. High A/A variability is explicit; do not claim statistically established negligible regressions in noisy fallback controls.

|Case|Titles measured|Paint ns A0/A1/B|Paint A/A|Paint B/A0 / B/A1 (wins)|Present wall ms A0/A1/B|Present B/A0 / B/A1 (wins)|Child CPU ms A0/A1/B|
|---|---:|---:|---:|---:|---:|---:|---:|
|normal|1200|2725.01/2018.20/349.65|0.788|0.148/0.177 (9/9)|39.22/34.24/28.43|0.637/0.585 (7/6)|60.33/49.46/60.67|
|small|1200|435.61/306.18/200.17|0.576|0.386/0.643 (8/8)|16.49/26.69/27.60|1.406/1.034 (2/4)|52.96/46.97/46.87|
|one|1200|625.41/262.30/335.85|0.454|0.821/1.251 (6/4)|20.81/18.15/18.04|1.138/1.591 (3/3)|50.70/28.82/27.01|
|empty|1200|70.74/72.55/73.00|0.991|1.031/1.086 (3/1)|5.59/7.77/7.40|1.355/1.138 (3/4)|26.13/19.26/24.61|
|spaces|1200|599.18/594.39/410.40|0.973|0.830/0.661 (6/6)|13.21/18.52/14.74|1.152/0.846 (4/6)|25.23/37.51/23.73|
|two_width|1200|266.01/251.29/227.97|1.002|0.750/0.676 (7/6)|13.05/12.54/10.67|0.988/1.001 (5/4)|27.26/27.20/25.21|
|fade|1200|2600.72/2083.77/1551.84|0.864|0.592/0.663 (7/7)|25.44/24.55/20.98|0.862/0.728 (7/6)|47.24/41.05/33.29|
|unicode|1200|1279.49/1932.62/1338.48|1.242|1.065/0.798 (4/7)|20.82/26.22/21.17|0.920/0.811 (5/8)|36.32/41.23/34.20|
|control|1200|853.85/1083.51/976.36|1.352|0.897/0.842 (5/5)|21.51/22.42/21.75|0.845/1.039 (5/4)|38.37/41.92/42.62|
|scroll|1200|2031.20/1976.53/1344.91|1.076|0.874/0.637 (6/5)|20.52/17.09/19.62|0.938/1.092 (6/3)|37.64/33.20/39.83|
|glow|1200|4860.24/2895.29/4025.26|0.571|0.833/0.971 (5/5)|23.69/18.72/19.48|0.869/0.989 (8/5)|35.40/31.93/29.54|
|clipped|1200|1973.37/2553.66/572.47|1.323|0.274/0.270 (8/8)|24.10/25.40/23.34|0.734/0.826 (6/7)|43.75/46.80/41.38|
|left|1200|2215.91/2384.42/212.99|1.246|0.102/0.146 (9/9)|21.58/27.42/14.79|0.584/0.431 (8/9)|43.92/39.56/29.95|
|right|1200|1023.21/1280.44/288.26|1.161|0.262/0.231 (7/8)|24.96/15.95/14.81|0.704/0.763 (9/7)|41.16/32.53/30.67|
|rail32|7680|1637.33/2588.78/548.83|1.505|0.128/0.244 (7/8)|54.00/87.53/58.52|0.673/0.687 (6/6)|92.83/103.41/120.35|
|wide32|7680|9050.87/8821.79/265.19|1.153|0.029/0.027 (9/9)|196.41/220.37/44.27|0.175/0.203 (9/9)|264.69/232.93/61.45|

- Strong admitted default title: 2.725/2.018→0.350 μs/title paid callback (B/A0 0.148, B/A1 0.177, 9/9 both) and full present 39.22/34.24→28.43ms per1200 frames (paired .637/.585, 7/9 and6/9, variable). Absolute callback savings1.67–2.38μs/title. This is actual route/isolated title work, not multiplying by event count for an application claim (actual frame count was unmeasured).
- Synthetic rail32 (same14-character title): total callback12.575/19.882→4.215ms/7680, 7/9 and8/9; full present noisy. Wide32: callback69.511/67.751→2.037ms/7680 titles, B/A .0293/.0266 all9; full present196.409/220.369→44.275ms/240 frames, B/A .175/.203 all9; child CPU264.691/232.934→61.451ms, .209/.231 all9. Strong above A/A; absolute paint 8.56–8.79μs/title or ~274–281μs per 32-title frame within this synthetic isolated fixture; not full-app FPS.
- Small2-character, two-width and spaces show positive callback phase. Fade, scroll, glow, Unicode and control show mixed/neutral-to-positive vs broad A/A, no reproducibly material slowdown established. Empty title callback medians70.74/72.55→73.00ns, +0.45–2.26ns, paired1.031/1.086 and3/9,1/9 wins; single glyph625/262→336ns with A/A .454 (6/9,4/9). Whole-present small/1/empty extremely noisy, process CPU setup dominant. One additional fixed dispatch/precondition on fallback; strict no-regression for tiny controls **not proven** by this run. If coordinator grants, retain current exact patch/artifact and repeat longer A/A/B short controls (no tuning candidate), preserving initial432 raw logs. No claim of zero overhead. 

## Native integrated validation plan — not executed yet

- Parent must grant exclusive compiler/CPU and cumulative edit. Reverify HEAD `ce0fb189...`, source preimage hashes, current cumulative diff SHA `e521f8c4b...`, lock `09771dfa...`, AGENTS and current staged candidate SHA. Source files exact HEAD, direct independent candidate. `git apply --check` then apply only the three target files in the cumulative tree, no working app branch push. Preserve baseline evidence and artifact hash before build; workspace free1.1 GiB currently, `/tmp`~514 MiB. Existing exact baseline executable backing ~225 MiB; avoid duplicate large binaries unless adequate free space and use a verified baseline preservation copy if needed. No destructive cleanup of shared targets. Abort if space or executor constraints.
- Use same successful native baseline environment (not obsolete source): `source <local pinned toolchain env>`, CPATH unset (exact prior fresh baseline), Rust/Cargo1.100.1, CARGO_BUILD_JOBS=1, CARGO_INCREMENTAL=0, CARGO_PROFILE_TEST_DEBUG=0, pinned offline lib env. From `packages/cli-rs`, `taskset -c 7 cargo test -p opencode-tui --test all --no-run --locked --offline`. Capture logs/build exit, artifact new exact mtime + SHA, linked libs; never run stale artifact on build failure. Verify only intended patch paths changed from cumulative baseline; lock unchanged. This rebuild should reuse fresh dependency artifacts; no extra package/Cargo compile without explicit grant.
- Direct new test binary (known baseline path `all-18bb3e768445bcff (preserved test executable)`, discover fresh exact from build log if hash/path differs), CPU8 and fresh private HOME/XDG/TMP; `--test-threads=1 --nocapture tabs::` all native tab tests, plus `animations::`, `hover_pointer::`, exact `config_live::a_settings_write_reaches_the_tabs_and_the_leader_timeout_at_once`. Real native tab tests cover auto layout, active busy frame/idle, background stream no frame, hovered marquee and reset, compact tooltip, rail overflow/width, close/reorder/permissions and split resize. Additional `plugin_reads::tabs_open_move_and_close_as_ts_does` and `plugin_reads::a_claim_hears_of_tabs_keymap_and_theme_changes` as independent controls if within time. Existing fixture already native full Capture but product all test verifies actual three caller integration. Run actual `perf::stream` ignored once on new artifact only if asked, functionality `done streaming`; prior baseline diagnostic timing not release A/B. If failure, preserve exact result; distinguish known baseline failure only with same exact prior artifact, do not weaken tests.
- No numbering/publication until coordinator acceptance, source parity/native/perf gates complete. No core/extensions/contract/pin/Forge edits.

## Artifact hashes

- `candidate.patch` `0a4f980a716c8b7ed04bd2cfbb09d70e61422c4144f65916a64dfa1eb7ad0b05`
- `marquee.rs` `b8c06113f69d835d0d4f278347d330b2a4dc74cace30b3f20beebd03a99ea780`
- `strip.rs` `d226c0426bc6f5cd9c3ad4a9739ade796b770a03dc784226c301852a2032a8ec`
- `rail.rs` `aa8f9385db15f1039c194f046187613210d05eab22013c70702d4e13eb4bb6cd`
- `original-marquee.rs` `3c33c45833b3cc2d9a24b460c935b6fb8bc2955171d326829865de6a8778722a`
- `paint-common.rs` `7ab45603e903c0f2d95a6f451fc9fa733ad92dbf73f321ee5497a2901b025ad0`
- `glow.rs` `4df301110cbd45d35eee60f6ac8055ae23ed113855db23bbe5f9301408b7dbdb`
- `fixture.rs` `f15e832f150dd2e2775a87fc44bb4d8736c77a439ad9de752e3f942aca86ee99`
- `build-linked.py` `daff1c0226698cc0eda602cc3918540d9926f3c03dd3cc7879060a06ca7481f0`
- `build-linked.log` `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`
- `linked` `0ff4faad6882b2b626d7710915165e08d187940ffefe42223a531d8d21b75756`
- `native-parity.log` `041965b985a04bae7b2574b639ec4bf96142b06ef8f8bb40458f97478ece9993`
- `run-timing.py` `19a19e4a5ac784c1f121eaaedb01e5c48dc719e7cc677707a20b0b20931156bd`
- `timing.csv` `f8c851f7c72ef9e83ab84bed89633df7fa8cca162fbe588e810ac3277d3ebf71`
- `timing-summary.json` `e785735887ccb9e8d17ff6ed72fdc4a746364d78392dfba6c5b9faa62aba4f9a`
- `timing-driver.log` `0eb70f2e20c588abd92e42aa71c0ea148b8de597231836c887a878dde3e02f81`

All 432 raw per-process logs verified SHA against `timing.csv`. Raw source files and initial baseline report preserved.


# Same-artifact long ordinary controls (supplement, not candidate tuning)

CPU8 sole coordinator grant; unchanged exact candidate SHA0a4f980a716c8b7ed04bd2cfbb09d70e61422c4144f65916a64dfa1eb7ad0b05 and linked artifact SHA0ff4faad6882b2b626d7710915165e08d187940ffefe42223a531d8d21b75756. Original 432 runs/report unchanged. Same System allocator, same fixture and pinned native OpenTUI, warm20, 24,000 measured headless present frames/one title, 4 cases ×9 paired rotating A0/A1/B =108 fresh processes. All exit0, same complete screen digest per case, measured callback counts exact. Raw hashes verified. No compiler, cumulative apply or candidate edit. This run reduces process-setup weight but host A/A variability remains substantial.

|Case|Paint callback ns/title A0/A1/B|Paint A/A|Paint B/A0 / B/A1 (wins each)|Present wall ms A0/A1/B|Present A/A|Present B/A0 / B/A1 (wins)|Child CPU ms A0/A1/B|CPU A/A|CPU B/A0 / B/A1 (wins)|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|one|277.54/392.29/434.82|1.392|1.330/1.056 (3/4)|260.06/349.89/331.58|1.265|1.012/0.906 (4/6)|325.79/361.49/405.25|1.260|0.918/0.922 (5/5)|
|empty|177.98/151.02/140.29|0.923|0.801/1.062 (5/4)|143.13/148.91/197.09|0.948|1.145/1.070 (3/4)|162.72/156.98/193.97|0.986|1.045/1.003 (3/4)|
|small|423.15/539.02/279.67|1.199|0.686/0.580 (7/9)|223.14/304.05/234.03|1.298|1.048/0.984 (4/5)|225.55/281.23/244.48|1.271|1.062/1.051 (3/4)|
|unicode|1435.13/1783.57/1912.63|1.343|1.220/0.880 (2/6)|424.27/481.54/539.06|1.046|1.217/0.882 (3/6)|460.26/465.31/557.16|1.032|1.211/0.888 (3/6)|

Interpretation (not a claim of strict zero ordinary overhead):
- One glyph fallback: paint medians277.5/392.3→434.8ns, A/A1.392, paired B/A1 1.056 and B/A0 1.330, 4/9 and3/9 wins. Whole child CPU paired .918/.922; no coherent material faster/slower whole-frame signal. Extra guard fixed work; phase regression relative to the lower A0 not beyond A/A spread; cannot exclude tens of ns phase overhead.
- Empty fallback: paint medians178.0/151.0→140.3ns, paired .801/1.062; child CPU1.045/1.003. Whole-present wall B/A1 1.070 and B/A0 1.145, fewer wins and repeats short-run wall direction; raw raw medians 143/149→197ms over24k. This is a real warning, not silently discarded. Same native record sequence (no title command at all) and neutral paired child CPU make wall-only attribution to product extra fixed guard unproven. Host/process scheduling variable. No strict empty wall no-regression claim.
- Admitted small2-char paint423/539→280ns (paired .686/.580); whole child CPU1.062/1.051 within A/A1.271. Unicode fallback paint1435/1784→1913ns, paired1.220/.880 against A/A1.343; child CPU1.211/.888, opposing controls and no consistent slowdown versus both. No stable material CPU/title-stage ordinary regression established, short/long wall ambiguous. Conditional recommendation: proceed integrated validation only if coordinator accepts this evidence bar (strong source and admitted-phase gain, full native parity with no consistent material CPU ordinary loss), not strict all wall ratios. Do not tune to force acceptance; preserve negative/ambiguous control.

Hashes:
- `run-long-controls.py` SHA `168bbe15c6c72552230059741b27bb54acf5d4a2cff921ed86e0e2f909ced7f9`
- `long-controls-driver.log` SHA `69cbeae0ee7357c488301493c32e4091e1b85f7a4940e4ea7186518dc6f4f3e7`
- `long-controls/timing.csv` SHA `29f6d74d0e569c6768303a6f7a5f5860827af8a846816b8515e311693295961c`
- `long-controls/timing-summary.json` SHA `214ba286ea06e23506882aadb71f773e378f367c5ab311d18c967417a2a9f86e`


# TUI uniform-title exact integrated native supplement

**Result:** actual candidate library + native integration test artifact build GO, 31/33 selected tests pass, 2 pre-existing failures reproduced on exact old artifact with same assertions (plugin full failure screen byte-identical excluding runtime thread ID and elapsed time). No new native failure observed in selected tests. Isolated full-cell native parity 10/10 remains exact. Strong admitted phase evidence and fallback ambiguity documented separately; acceptance decision remains coordinator, no numbered publication here. Staged cumulative shadow now contains only this candidate on previous cumulative source, awaiting root acceptance/reversal direction. No application main push or pin/Forge/contract changes.

## Exact reversible baseline and source

- HEAD actual `ce0fb189766649bf7780018b6e11c98e517b1fb9`, prior cumulative diff SHA `e521f8c4b5615bfe526be4cadce222e4122b0fda0e52bb22b6d34dd0a83460b8` snapshot `cumulative-source-before.diff` (285280 B), prior status snapshot SHA51826a792a5d1917ed7322a6a767e3cc02c7ded30c8ab67b27c617c66d378d16. All target preimages exact HEAD; candidate direct no DOT dependency. Before apply exact candidate SHA `0a4f980a716c8b7ed04bd2cfbb09d70e61422c4144f65916a64dfa1eb7ad0b05`, patch-id add2ca2a…; applied only three paths to isolated shadow `isolated cumulative TUI checkout` after explicit grant. Post hashes marquee b8c06113… / strip d226c042… / rail aa8f9385… exact staged candidate. No unrelated paths changed: composed `git diff --binary` SHA `2537c24cad2e2b9f3f4132933d606fb49611b09f5c6c3dcd5b3ff9a52cfb3347`, excluding three candidate paths reproduces prior e521f8c4… exactly. Reverse `git apply --check` PASS, lock SHA `09771dfa222e7ebdd07d001c254871ce5e83a7992c5b4be0cc0e7ee5bd36f5c1` unchanged. Git-generated patch-id differs context vs difflib emitted patch; exact pre/post source byte hashes independently verified.
- Old baseline native executable `all-18bb3e768445bcff (preserved test executable)` SHA `77051005f61ae3054f33e537b7dd15984f62d1d56ffbdcb244196e34d2b49f36`, same-device reversible move outside target, exact bytes verified before move, after move, and after candidate build. Old `.d` small verified copy beside it. Original target output absent before Cargo; no deletion. Old fixture profile report [published TUI profiling report](../../../research/architecture-500/profiles/tui-native-diagnostic-20261231/REPORT.md) SHA5b6e4b36… remains baseline evidence.

## New genuine integrated artifact

`source <local pinned toolchain env>`, CPATH unset as previous successful exact fresh baseline, Rust/Cargo1.100.1, CARGO_BUILD_JOBS=1, CARGO_INCREMENTAL=0, CARGO_PROFILE_TEST_DEBUG=0, from `packages/cli-rs`: `taskset -c 7 cargo test -p opencode-tui --test all --no-run --locked --offline`. First wrapper missing `/usr/bin/time` exited127 **before Cargo invocation**; preserved log, shell `time -p` wrapper used for sole actual Cargo run. Reused dependencies; fresh actual opencode-tui lib compiled then all integration artifact linked. Actual Cargo exit0, reported4m33s (`real273.18s`, user231.43, sys32.34), no unexpected compile warnings/errors (existing store/plugin/TUI dead-code warnings). Fresh executable `all-18bb3e768445bcff (preserved test executable)`, hash `60d094b7b558895cf07141eaa4b534a6fbde62d53c55a3b5ca020f3ba14b772a`, 235383352 B, actual new mtime16:27:26 vs prior15:59:29 executor local clock. ldd no missing. Not stale artifact, not release. Source diff/lock rechecked after native link. Existing test-profile actual native library, no additional full lib unit rebuild needed: candidate's new full-cell unit test already executed from exact source-linked isolated native artifact. No broad cleanup, workspace ~865MiB free after build, /tmp~497MiB.

## Native test evidence

Actual new integrated binary same SHA before each selected test group, separate fresh private HOME/XDG/TMP, CPU8, synthetic Memory adapter, no user sessions or live server. `--nocapture --test-threads=1`, `--exact` for the named individual filters. Tests did not run on stale binary or alter source. Result group table:

|Filter|Passed|Failed|Exit|Raw SHA256|
|---|---:|---:|---:|---|
|`tabs::`|24|1|101|c9217d23bd6f42766736f6d9c5ad024a40ec3c9d74ac0729ecdbedf5f44b7039|
|`animations::`|3|0|0|e10774749bd2c913e31caa6abb040796bca8dcba52c9e6b7875d91f15b8df0f5|
|`hover_pointer::`|2|0|0|8bed7298e8a9ff590be4ef82e985b24a871f1ebb36301da361770200b1f2ff95|
|`config_live::a_settings_write_reaches_the_tabs_and_the_leader_timeout_at_once`|1|0|0|d91112a103bb4cc1b1e245e86f641c8c24401e3e1f67db66eeb00e36b0cd89a7|
|`plugin_reads::tabs_open_move_and_close_as_ts_does`|1|0|0|4e6847c9da13be95717a3c1be60045f6f8c08bd18e1ad87f982687ad8fa83335|
|`plugin_reads::a_claim_hears_of_tabs_keymap_and_theme_changes`|0|1|101|7985cd51f1ef245bd7aba3b4daa7d0c95eeed07d6ffec85fff048676b3acc276|

- Relevant real product paths passed: auto layout (left rail vs strip), busy pulse and idle stopping, background stream no frames, hover marquee and reset, compact rail tooltip/scroll, vertical rail overflow, resize/reorder/close/background permissions and split panel, animations3/3, pointer2/2, live config, plugin open/move/close. Candidate native test groups **not fully green**: two failures.
- `tabs::managed_open_error_still_closes_an_absent_or_unauthorized_tab`: candidate at tabs.rs:961:9 status404 expected selected Session ses_a, actual ses_b. Preserved exact baseline binary run fresh `--exact` same test exit101, identical assertion, location, status, left/right. Baseline SHA8974d17c6675645bbf32f5984343f601ec10df1187636972d0f0b62006f2e811; candidate group SHA c9217d23… above. Not newly induced title paint failure; no test weakening.
- `plugin_reads::a_claim_hears_of_tabs_keymap_and_theme_changes`: candidate at plugin_reads.rs:449:5 expected `p0b w160 system`, screen shows `p0b w133 system` after rail width/theme. Preserved old exact baseline `--exact` exit101 same failed assertion and entire displayed screen. Raw baseline SHA59193a61bd703c75677bb17292ae7b7d8bd7dff211e69cb6b603a84f9d6ead53; new SHA7985cd51… above. Programmatic normalized complete logs identical when only runtime thread ID and elapsed result time stripped. This is demonstrated pre-existing, not fixed in this independent patch.
- Total 31 passed, 2 failed in 33 selected actual native tests; both failures reproduce pre-candidate with same evidence. This is not 33/33 PASS or claim whole suite passed. No remaining unclassified failed candidate selected test. Actual unit native full Capture parity in separate same source artifact 10/10; `perf::stream` native baseline already diagnostic, no new whole-app timing claim.

## Related exact evidence / limitations

Initial native candidate isolated report `REPORT.md` SHA95f3374f5b8ce98669e9da20470d4db0a69f980c3533ed4f33f9b64366c098f6: 10/10 exact native, 484 full-cell comparisons, 432 timing controls, actual normal title phase2.02–2.73→0.35us, wide32 stronger. Actual record bytes1232→96/title by exact source calculation. Long unchanged-artifact ordinary controls supplement `long-controls/REPORT.md` SHAcb4483f99494019ab44b03898d97a75bc5d9657c5fe2b6db8783408450988af7:108/108 runs digest exact, no stable material CPU ordinary fallback loss established; empty wall-only signal ambiguous (strict wall no-regression not proven), source constant guard overhead not claimed zero. Preserve negative control; coordinator decides. Release/real terminal/GPU/FPS/PSS/whole app acceleration not measured.

## Raw manifests
- `candidate.patch` `0a4f980a716c8b7ed04bd2cfbb09d70e61422c4144f65916a64dfa1eb7ad0b05`
- `cumulative-source-before.diff` `e521f8c4b5615bfe526be4cadce222e4122b0fda0e52bb22b6d34dd0a83460b8`
- `cumulative-source-before.status` `51826a792a5d1917ed7322a6a767e3cc02c7ded30c8ab67b27c617c66d378d16`
- `integration-source-proof.log` `750bffccb44c64a923c97249199f431c31b3de9c56fe97be295fad16aabf6205`
- `integration-build-wrapper-missing-time.log` `3e737f6a9117cec194b02103b357f8668fae9adb86a8a8cd0bf25efab8948548`
- `integration-build-env.log` `5ec2392a2e2c35d1904b2a566e314c920837a0879be973da27e2dcb2727aa572`
- `integration-build.log` `897451fb580771d2efd06a3e9469e9b6751b954279fa330a557f3814bb2bfec9`
- `integration-build-time.log` `efd345ff607c9023eb3330ea7244126633aa63a94d490ac7bcd52b1e0b8bb547`
- `run-native-integration.py` `6d0ced7900a2b095da6b5f8b7138e982db35ee0fc48f9fb95ad8182d4f9c364f`
- `native-integrated-results.json` `2913f580b27209fe0ebcd215eb97a7fc5f4c5bb7608ad3f9444b8a6a9b2ed651`
- `native-integrated-driver.log` `f1d1044dc36c604ac1ab245be7c75d52b9d78b9f6e815888ea063f392112415a`
- `native-baseline-failure-tab/run.log` `8974d17c6675645bbf32f5984343f601ec10df1187636972d0f0b62006f2e811`
- `native-baseline-failure-plugin/run.log` `59193a61bd703c75677bb17292ae7b7d8bd7dff211e69cb6b603a84f9d6ead53`
