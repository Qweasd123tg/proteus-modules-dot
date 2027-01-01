# Android hybrid packed archive V2A — fast gate HOLD

**Decision: STOP this prototype.** Source-only architecture experiment; no numbered product patch, native integration, APK, device, application CPU/RAM or PSS claim. The flat short lane and block folds fix several V1.2.2 weaknesses, but packed nonempty rewind, late dense rows, and post-rewind lifecycle controls still regress materially. The predeclared fast rejection gate fired 19 metric flags across 12 distinct cases. Comprehensive 97 cases and 18 lifecycle cases were not launched. Do not tune the threshold against this result.

## Actual scope and method

Android immutable base `2bee191c3fa581e07a4e601913272ae873f3b685`, wire blob27aeb5cb, session.rs86eedea1. Actual live Thread is not changed. V2A archive-only host prototype preserves old Flat physical owner through existing 4,096-row speculative-prefetch boundary (not a foreground cap). First larger admission moves old VecDeque via its owned iterator, no intermediate collected wire Vec, leaves unchanged; later packed mode remains while nonempty even after smaller rewinds. Zero reset/clear restores flat. Block consuming fold/rfold uses native VecDeque slices instead of per-row ArchiveIter::next. Original logical prefetch charge and row authority/order unchanged. Desktop actual page≤100 rows/96KiB text, 50k archive conditional; no actual distribution or user-device claim.

Actual Rust1.100.1 opt=s/panic=abort/CGU16, pinned serde1.0.230/uuid1.29.3 artifact closure. Fresh ELF link5.300s, 146 clean build/disassembly records. Actual optimized Flat scans 2f616/2f828 branch once and tail-jump to literal old2e570/2e849; packed2c95d/2c9c8→ArchiveIter folds2996e/29b13→native Core deque slice fold2eae3/2eb70, 80B row/200B block strides. No per-row ArchiveIter::next on direct scan, no DCE. Hybrid append2f436/prepend2f62a compare4097 and call literal old2e36f/2e3fd or promote2f382→owned deque iterator2953b. No intermediate wire collection, actual 472B owned moves. The Flat mode still adds a fixed branch/header, not byte-identical full-call code.

Fast gate: 60 predeclared cases ×3 balanced ABA/BAA/AAB triples =540 rows, CPU5, same ELF fresh process per sample, 102 parity lines, 264 logical capacity rows, 629 child groups clean. Entire167s suite completed. Independent rehash and verification of all output files, full plan/order/units/checksums, all 102 parity cases and explicit fold/rewind/crossing oracles, all capacities/policies/clear and literal old Flat capacities before crossing. Gate threshold: B worse than both A in all three triples, median adverse≥10% and greater than A/A spread (wall or all3 valid CPU triples); literal flat noise and one-time migration separately reviewed, no auto pass.

## Logical storage result

Requested row/column/block backing plus leaf String capacities only; allocator rounding/metadata, actual allocation events, RSS/PSS not measured. Host layout old Message472B, HistoryCursor56B, packed Core80B, Block200B, old owner32B → hybrid40B (packed owner40B). Ordinary new Flat below/at4096 matches **all** old heap capacities exactly, unlike V1.2.2 single-row +408B. All 264 records preserve row counts/leaf capacities/leaf owners/original logical policy. Clear all backing zero.

| Shape active | Old requested bytes | Hybrid requested bytes | Old→hybrid after rewind |
|---|---:|---:|---:|
| plain1 |512|512|472→472 (0 retained Flat)|
| plain100 |51,200|51,200|47,800→47,800|
| plain4096 |2,228,840|2,228,840|263,680→263,680|
| plain4097 |2,228,880|504,440|263,680→69,800 (packed)|
| plain50,000 |25,658,528|6,102,400 (−76.2%)|3,201,536→766,720 (6253 rows)|
| tool100 |54,200|54,200|48,250→48,250|
| tool4097 |2,351,790|1,419,926|279,130→184,130|
| tool50,000 |27,158,528|17,202,400 (−36.7%)|3,389,126→2,154,886 (6253 rows)|
| full receiver-only4097 |2,417,342|2,311,078|287,370→295,370 (+8,000)|
| full receiver-only5000 |3,078,864|2,802,800|350,424→357,584 (+7,160)|

Large plain50k backing owner count1→501; tool50k1→2501. Full receiver-only all optional fields is intentionally adverse legal receiver shape, not current Desktop distribution.

## Timing result

All60 case rows in exact raw CSV; selected and all decisive cases summarized below. Per triple A = mean(A0,A1), B = candidate. Report median normalized ns per whole owner operation for mutation/cycle, ns per visited row for iterate/range. Median paired B/A−1; counts are strictly better/worse than both old values, A/A median absolute difference/mean. Wall3 triples each. CPU valid only total CPU and wall≥20ms and CPU≤1.10×wall+1ms, all three valid for ratio. **217/540 CPU rows invalid including109 zeros** (217 short,23 over-accounted, overlap), 92/180 valid CPU triples,29/60 all3 and28/60 none. Partial CPU descriptive only; no invented ratios.

| Shape | Phase | Wall ns, paired and wins/losses | Valid CPU ns, paired and wins/losses |
|---|---|---|---|
| plain 1 | append | 526.356→427.909; -18.7%; 2/0 of 3; A/A 23.8% | 528.810→422.985; -20.0%; 2/0 of 3; A/A 25.0% |
| plain 1 | prepend | 392.990→442.820; +8.9%; 1/2 of 3; A/A 3.7% | 400.321→466.758; +12.0%; 1/2 of 3; A/A 0.1% |
| plain 100 | iterate | 2.186→2.341; +9.7%; 0/3 of 3; A/A 1.7% | invalid |
| plain 100 | range | 7.484→7.094; -5.2%; 2/0 of 3; A/A 10.6% | 7.302→6.971; -3.0%; 1/1 of 3; A/A 10.6% |
| tool 100 | range | 8.795→9.835; +7.6%; 0/3 of 3; A/A 5.5% | 8.859→9.780; +6.4%; 1/1 of 3; A/A 11.9% |
| plain 50000 | prepend | 50854414.500→9281214.000; -81.7%; 3/0 of 3; A/A 11.3% | 51319647.833→9395041.000; -81.5%; 3/0 of 3; A/A 13.0% |
| plain 50000 | iterate | 16.219→7.670; -51.5%; 3/0 of 3; A/A 6.0% | 15.995→7.334; -53.2%; 3/0 of 3; A/A 12.9% |
| plain 50000 | range | 29.863→18.539; -37.9%; 3/0 of 3; A/A 2.0% | 29.379→18.756; -36.2%; 3/0 of 3; A/A 2.5% |
| tool 50000 | append | 15148392.333→9246623.000; -40.0%; 2/1 of 3; A/A 16.8% | 14755003.667→9335676.000; -33.2%; 2/1 of 3; A/A 19.4% |
| tool 50000 | prepend | 72392387.833→13276466.667; -76.9%; 3/0 of 3; A/A 20.1% | 72038481.000→13361858.333; -76.2%; 3/0 of 3; A/A 19.5% |
| tool 50000 | iterate | 18.338→11.335; -39.6%; 3/0 of 3; A/A 25.6% | 18.334→11.320; -37.1%; 3/0 of 3; A/A 17.6% |
| tool 50000 | range | 38.149→28.904; -10.3%; 3/0 of 3; A/A 16.5% | 37.293→29.164; -8.1%; 3/0 of 3; A/A 11.2% |
| tool 50000 | rewind | 7125774.167→9746222.333; +50.9%; 0/3 of 3; A/A 13.2% | invalid |
| full 5000 | range | 32.359→35.442; +9.5%; 0/3 of 3; A/A 4.5% | 32.288→35.416; +10.5%; 0/3 of 3; A/A 4.1% |
| full 5000 | rewind | 907881.281→1623389.438; +78.8%; 0/3 of 3; A/A 20.2% | invalid |
| plain 0 | post-rewind-append | 138.075→165.025; +19.2%; 0/3 of 3; A/A 2.0% | invalid |
| plain 100 | post-rewind-range | 6.772→15.762; +132.7%; 0/3 of 3; A/A 9.2% | 6.918→15.623; +125.8%; 0/3 of 3; A/A 18.2% |
| tool 100 | post-rewind-range | 8.804→14.811; +62.2%; 0/3 of 3; A/A 7.0% | 8.746→14.966; +57.2%; 0/3 of 3; A/A 3.1% |
| full 100 | post-rewind-range | 11.138→16.915; +50.9%; 0/3 of 3; A/A 3.5% | 11.568→16.872; +45.9%; 0/3 of 3; A/A 5.3% |
| mixed 4197 | late-dense-range | 9.987→18.877; +92.8%; 0/3 of 3; A/A 1.9% | 9.991→18.922; +89.4%; 0/3 of 3; A/A 0.5% |
| mixed 4197 | late-dense-rewind | 16983.100→26272.225; +74.3%; 0/3 of 3; A/A 41.7% | invalid |
| tool 100 | post-rewind-prepend-cycle | 662.387→2601.504; +281.8%; 0/3 of 3; A/A 11.4% | 679.364→2599.376; +278.9%; 0/3 of 3; A/A 11.6% |
| full 100 | post-rewind-append-cycle | 334.391→612.548; +84.3%; 0/3 of 3; A/A 2.4% | 319.939→639.928; +100.0%; 0/3 of 3; A/A 0.3% |
| full 100 | post-rewind-prepend-cycle | 414.748→4325.466; +942.9%; 0/3 of 3; A/A 0.7% | 439.640→4307.046; +878.7%; 0/3 of 3; A/A 0.2% |

Large-history CPU wins survive: plain50k prepend 51.32→9.40ms (paired −81.6%), iterate15.995→7.334ns/row (−53.2%), range29.379→18.756ns/row (−36.2%), tool50k prepend72.04→13.36ms (−76.2%), iterate18.334→11.320ns (−37.1%). All three valid pairs strictly better than both old for these. Ordinary short Flat improved storage but not universal timing: one-row prepend +8.9% wall, small plain100 iterate +9.7% wall (all3 adverse, just below formal kill threshold); other ordinary comparisons noisy/inconclusive.

**Rejection:** tool50k rewind 7.126→9.746ms wall (paired +50.95%), full5000 rewind0.908→1.623ms (+78.8%); full5000 bounded range valid CPU+10.49%. Post-rewind100 packed range plain+125.8%, tool+57.2%, full+45.9% valid CPU. Late dense range+89.4% valid CPU; late dense rewind+74.3% wall. Tool100 post-rewind prepend/truncate cycle +278.9% CPU, full100 append/truncate +100.0% CPU, full100 prepend/truncate +878.7% CPU (0.440→4.307μs per cycle), 3/3 above both. These are actual combined admission+truncate cycles, not append-only. Plain zero post-rewind append +19.2% wall. Exact guard kill flags independently reproduced; no comprehensive run.

One-time true migration is explicitly measured and excluded from automatic steady-state kill rule, not hidden: plain4096+1 append ~0.403μs old→593.8μs hybrid, prepend0.539→595.7μs; tool4090+100 append28.98→980.39μs, prepend14.30→1240.05μs; full4096+1 append0.436→1827.83μs, prepend0.579→2004.75μs. Wall-only (CPU floor invalid). These are per owner operation, include moving existing rows. Legal large archive can amortize, but one-time extra work and old+new temporary backing peak need separate actual UI/native measurement; no PSS. No empty threshold sweep.

## Why park rather than V2B tuning

A small nonempty-rewind decompaction to Flat would avoid post-rewind range/cycle regressions, but introduces another bounded migration and could worsen already adverse full5000 rewind; real large tool rewind keeps6253 rows, above4096, so this cannot fix +51% wall. Bulk suffix truncate may reduce explicit block pops, but not many retired column owners, field destructors or late-dense scan behavior. A general packed owner with dense fallback needs a materially different ownership structure and actual producer frequency/native profile, not a tiny threshold patch. Preserve substantial findings, no automatic V2B source or microbench loop. A future isolated architecture can revisit dense block ownership or true cold immutable plain segments only after source/actual scenario proof. User wants large fundamental gains rather than filling count.

## Exact audited artifact identities

Relative stage file labels only. Exact corrected raw outputs and source prototype may be attached as research evidence. Build receipts contain environment paths; preserve original privately or sanitized derivative with original SHA noted.

| File | bytes | SHA-256 |
|---|---:|---|
| packed_archive.rs |28802|671e4d82dea2d70cbb715fa7d81f9065ba5a24d6ffd2e3ae3583214935d6e55a|
| hybrid_archive.rs |3433|94d2e24f944cf3a6bec7184ccd32b7318b8ba6cd0fd411a7cd29afd748ac1eaa|
| fixture.rs |36563|ff3526b233c5f6429e6669d31646e825d8f8dcd04d796473cb4e1b25bb073f86|
| old_phase.rs |3922|cc2c2db62b63933ccbd13f2128b493698a0e7d404532c693b768ed53b4d2753f|
| wire.rs |13567|fc64543cbb12c240b833eaba185a31eab10e31dd32cb54e8f9ff9288b9649871|
| prefetch-source.rs |28267|9ad7779818135dbfb2ef9b0a2a7982ada7ca365ca3e6c133813d0e241767ec87|
| phase_supervision.py |5438|537ecf995264b83c18c58e92bcff0090811a82622eec13eb12ea96e1f07f479a|
| guarded-build.py |14907|55f75b21fa2947c1e4081b18db26f4f3738fc658cc0cbf106ccead1c66a9bac2|
| run.py |29470|e4ab99c9e6f14b79b1e308de6984c2ef1afaf2837c7c639f6019021e4d9e1c27|
| fixture-system |4673256|ed00daf96d0684bd1afb43535cadad3c918929cc864ba1aa009705619a042e86|
| build-receipt.json |188323|e215cb58f8f3b1c84dd13d6f39cf5dc082058cac06302435e869d42654734df4|
| symbols.txt |175038|bf24c229392f02b5c899480bc5e873a853f17dc4e4e416f6d8145989cb78432c|
| disassembly.txt |606875|4326a4534072f276c6c6e1a178b0ada8c9e3873ec46a5a4a6d669fe9e60d0392|
| results-fast-gate/manifest.json |12717|5f6943252037638324636668a401b249b8ad96984d5ad16074209cff1cb0f3ef|
| results-fast-gate/raw.csv |39059|f15d5c417bc6f73c3bd2076b93d33f8966268e494d674b14c9ce6c6c87b73a7e|
| results-fast-gate/parity.log |4846|83ccc8547b630f9a416c445a4d533445c44ecfea0c072636beb6870cc2186462|
| results-fast-gate/logical-capacity.csv |21108|c1b9728168f396c8e7fcde1c0ad75972d5e013c86b21d934ae5e90d1eb3eea3c|

Previous V1.2.2 completed HOLD manifest4b5482cae8ac7f9029d30312b23eac986f977082299ce345c15dc32359426c7f; V2A is independent, no replacement of old results. Exact prior dependency receipt aad485382b616f01b09e382a98fed3210f0ba1d6fe8f3b0d684dbb925f298f4b. No accepted patch count.
