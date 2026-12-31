# Scroll saved-anchor origin — V2 native geometry isolated result

**Status:** source reviewed GO, actual isolated native parity PASS, positive measured native geometry phase, conditional integrated GO (coordinator decides). No accepted patch number, app source change, or release/full-scroll performance claim. Ordinary empty/excluded fixed nanosecond overhead explicit; no microtuning. Candidate exact SHA `813f2bb674d7ba983def48cc47d7ccae83299432661a3db59227aad6edae345e`, stable patch-id `ff45a4a8db68653b4461515117e0bb6cdcce005e`; preserved baseline/source and direct HEAD proof described in `SOURCE.md` SHA046c48ed… and `INTEGRATION-PLAN.md` SHA40b35370…. Independent clean HEAD ce0f forward/reverse exact. Relative to prior accepted #1412 composition, list pre Git fd4524f3/SHA f582ca94, candidate post Git49ddef0a/SHA c9150236; check final actual Detail disposition before integrated application.

## Real path and structural benefit

`perf::scroll` actual baseline diagnostic 403 commands, 500 messages/5000 parts (TAIL_ROWS40/BACKFILL60/MARGIN60 weighted), CPU2.569s and measured-thread 54.54MB cumulative allocation churn, synthetic unoptimized headless, no capture inside loop. Actual away/restored `move_by`/navigation/layout→`update_away`→`save_anchor`→`Transcript::anchor` previously reads content origin via native `ot_scene_get_layout` for every positive-height eligible row. Candidate snapshots origin once during read-only full scan, lazy rows borrow only on first eligible key, exactly preserves key order, first ties/NaN/zero/unknown/skip, empty fallback and mutable rows during reconciliation, no longer-lived state. For N eligible positive-height native rows, N row rect queries remain, origin queries N→1 (0→0 when none). Actual product number of anchor calls or mounted row counts in `perf::scroll` not logged; native fixture measures phase and actual eligible rows, no extrapolation to event count or user 50k.

## Pinned native evidence

Isolated exact source methods preserved from previous current snapshot, actual native `ScrollBox` with `LayoutMode::List` and View wrappers, real `opencode_store::MessageKey`, exact RowKey/Part/GroupId/Kind definitions; baseline and candidate same binary. Rust1.100.1 `rustc -O --test -C codegen-units=1` one link CPU5, existing exact current test-profile Store rlib SHA7383391da8dc3ab771fdaa3f186847d3520bc98776e20f9b400b4b4a3dea310f and OpenTUI0.9.15 SHA771ce1814be9933c8c9e268daf89bb8cb0cd444543d9b100c54c2e9ee738c755. ELF x86-64 PIE dynamic, BuildID b28f41970ade3e6f7cd8507beb7f20bdb19e7100, fresh42MiB SHA `1c23db2baec41c43f92fca5b9c0e97d78a6cdbcedf085cd6dd8bf77d0cf45ff8`, link exit0 no diagnostics, ldd no missing. No Cargo/product source modification.

- Native parity 2/2 in0.54s: real native actual layout positions 156 (13 scenarios ×2 terminal sizes ×6 scroll positions, exact RowKey/bitwise screen offset), origin call count on real native reads and old/new methods; actual held mutable rows borrow in empty and excluded cases, no panic. Pure exact source 288 bitwise/reference/read query combinations (6 mounted sets,8 top,6 origin) including NaN/inf/±0, equal/reversed geometry, zero/NaN height, unknown/excluded, two lazy mutable-row controls. Native equal geometry aliases compare same real View rect; no assumption of sorted rows. Candidate no change to native position/selection/anchor restore.
- **Native zero-height caveat**: a nominal `View.height(0)` in this native List fixture produced positive laid-out height, seen by actual native count `eligible=1` for `zero-1`; it is a real one-eligible-row control, not proof that native widget had height0. In mixed60,43 actual positive eligible (nominal zeros may be native positive). Exact pure source unit tests height=0 and NaN height; native N=0 verified via empty/excluded/unknown. No claim true native hidden zero-height tested. No need to alter product to get nominal zero fixture to force native; disclose, optionally test a hidden actual wrapper under future grant, no additional compiler here.

## System-allocator phase timing

One unchanged exact ELF. CPU5 exclusive timing (runner only affinity5 instead of initial8). No global counting allocator. 13 cases ×9 rotated fresh A0/A1/B =351 processes, all exit0/digest stable per scenario and actual positive eligible count stable across four scroll positions. Probe builds real native widgets and lays out scroll at four positions, asserts old/new exact bit output at each before timed loop, no screen capture or layout mutation during each repeated measured anchor scan, `black_box` around result; measured wall is anchor-query phase, child CPU includes startup/layout warmup/final output. Same native widget geometry and row count. Native APIs from existing unoptimized test-profile rlibs, optimized product-side extracted anchor source, not fully optimized release TUI. No memory/heap measurements or actual whole-application acceleration from this isolated phase. Per-anchor phase ns from total wall medians / calls, paired median ratios per run; child CPU ratio process-wide (near phase on large, startup dominates tiny).

|Case|Anchor scans/process|Actual positive eligible N|Origin queries old→new|Wall ns/anchor A0/A1/B|AA ratio|B/A0 / B/A1 (wins each)|Child CPU ms A0/A1/B|CPU B/A0 / B/A1 (wins)|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|normal-0|120000|0|0→0|19.96/16.45/31.65|0.881|1.397/1.417 (2/0)|19.93/15.55/15.24|0.935/1.193 (5/4)|
|normal-1|120000|1|1→1|374.47/408.98/375.57|1.287|1.038/0.806 (3/6)|61.92/63.02/59.62|0.963/0.875 (5/5)|
|normal-2|120000|2|2→1|650.94/808.81/562.90|1.255|0.847/0.804 (6/8)|95.75/125.70/76.58|0.878/0.742 (6/7)|
|normal-10|48000|10|10→1|3742.50/3426.21/2129.39|1.086|0.681/0.680 (9/9)|197.66/181.60/114.98|0.675/0.633 (9/9)|
|normal-40|20000|40|40→1|11112.57/14015.88/9241.55|1.078|0.754/0.669 (7/7)|241.88/298.23/207.48|0.785/0.698 (7/7)|
|normal-60|16000|60|60→1|16930.06/17151.81/11310.08|1.101|0.739/0.653 (9/9)|281.86/290.81/199.23|0.758/0.658 (9/9)|
|normal-120|8000|120|120→1|48851.00/38506.29/28021.02|0.869|0.568/0.659 (9/9)|394.89/330.98/217.64|0.587/0.691 (9/9)|
|normal-240|4000|240|240→1|89806.64/87269.64/53242.03|1.027|0.622/0.623 (9/9)|386.63/374.00/230.12|0.683/0.670 (9/9)|
|mixed-60|20000|43|43→1|16285.47/16047.10/11155.87|1.001|0.712/0.674 (8/8)|342.21/335.14/236.43|0.720/0.700 (8/7)|
|unknown-1|120000|0|0→0|30.99/31.44/32.71|1.000|1.391/1.083 (4/4)|31.46/24.05/20.87|0.669/0.920 (7/8)|
|excluded-1|120000|0|0→0|22.21/19.33/35.52|1.140|1.818/1.184 (2/3)|18.49/14.65/21.23|1.114/1.226 (4/3)|
|zero-1|120000|1|1→1|372.80/352.61/379.26|0.924|0.925/1.081 (5/4)|59.10/56.09/57.01|0.987/1.027 (5/3)|
|equal-20|40000|20|20→1|6491.09/6582.93/4071.03|0.965|0.619/0.659 (9/9)|272.24/254.00/187.16|0.661/0.691 (8/7)|

- Above noise in actual positive native geometry: n10 phase3.74/3.43→2.13µs/anchor (paired .681/.680, all9), n40 11.11/14.02→9.24µs (.754/.669,7/9 both), actual n60 16.93/17.15→11.31µs (.739/.653,9/9 both) and process CPU .758/.658 both9. n120 48.85/38.51→28.02µs (.568/.659 all9), n240 89.81/87.27→53.24µs (.622/.623 all9), child CPU .683/.670 all9. Mixed60 actual43 eligible16.29/16.05→11.16µs (8/9 both), equal20 6.49/6.58→4.07µs (9/9 both), exact geometry parity. Actual structural layout calls e.g. n60 120→61, n240480→241 (native calls, not heap bytes). Magnitude for isolated native phase only.
- Ordinary actual one eligible row neutral within noisy A/A (paired 1.038/.806, child CPU .963/.875), n2 positive work, nominal zero1 real eligible1 neutral (.925/1.081, child CPU .987/1.027). No reproducibly meaningful regression in eligible native path. Unknown1 no eligible, phase median only ~1–2ns higher (paired noisy 1.391/1.083,4/9), child CPU positive. **Empty no eligible** phase 19.96/16.45→31.65ns, paired1.397/1.417 and2/9,0/9 wins; **excluded1** phase22.21/19.33→35.52ns, paired1.818/1.184 and2/9,3/9 wins. Extra fixed ~12–16ns on no anchor, relative direction consistent and disclosed, no fake literal zero or strict all ratios no-regression claim. Startup-dominated child CPU tiny paths noisy. In actual ordinary scroll while away with laid-out rows, native geometry dominates; empty/excluded path not meaningful repeated eligible scroll. Root conditional judgment nonmaterial fixed nanoseconds eligible phase neutral/wide above noise, no microtuning. If integrated A/A/B full scroll shows no effect, report exact, not general acceleration.
- Next gate only on exclusive grant: exact baseline Detail disposition, matched accepted #1412 actual binary SHA60d094b7… if Detail reversed and artifact restored, verify source/lock; apply only anchor to isolated cumulative; native integrated selected away/head/tail/reopen/selection/resize/ordinary and actual same-composition `perf::scroll` A/A/B. Already prepared plan. Root queue owns compiler; no shared apply/experiment yet.

## Evidence hashes
- `candidate.patch` SHA `813f2bb674d7ba983def48cc47d7ccae83299432661a3db59227aad6edae345e`
- `before-list.rs` SHA `f582ca94e26ce528c9e6b6bc7b331c684a8ebd5aa4e31eea156ce41f20657766`
- `list.rs` SHA `c91502365a79f6ef0fcac9de5168ffc1d62478b069a241cfc93d6b61b0cea4eb`
- `types.rs` SHA `59ee3c3791fc0642c7824aecb80ade662718842b3abde6b8931057a16af8429d`
- `source-extracted.rs` SHA `9ed651f1375879a9a175e7b6f73c22d7005d8727f3ecf3596d9e1b1ea3a78616`
- `fixture.rs` SHA `78f0282be204c5c27098a1b7608c62ae07a51777f97c1237bae6a660d9223281`
- `build-linked.py` SHA `f2341f8689823945d8e2c0a1e1017c27facc7c0a297c4044600794b42abd25ef`
- `build-linked.log` SHA `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`
- `linked` SHA `1c23db2baec41c43f92fca5b9c0e97d78a6cdbcedf085cd6dd8bf77d0cf45ff8`
- `native-parity.log` SHA `2ae9fa39e8afdb7a6f2386e537516b9148015b23c7154ae0d2dfac934680881c`
- `run-timing.py` SHA `e4a480946d36df6a27468a5af6a978665e5a23472fb104513ef505ddb9050fa4`
- `run-timing-cpu5.py` SHA `e6b9e8bce754fd1aec454c0fa106d55c40f8059facb68465940e7cb35f82459a`
- `timing.csv` SHA `b4af158f66ec2d7cfbd61d63f5a5b777b9a7a6f243b2138f99352cbf87af8577`
- `timing-summary.json` SHA `46462f385a40c6820fc21af6121d0897d978fe56a5e8c3505644d2c29323babf`
- `timing-driver.log` SHA `de30d5b142bd4246d8075b7f677cbc88527aa8a19030813ed1ad945298571c36`

All 351 raw per-run logs SHA-verified against timing.csv. Source candidate and entire previous baseline unaffected.
