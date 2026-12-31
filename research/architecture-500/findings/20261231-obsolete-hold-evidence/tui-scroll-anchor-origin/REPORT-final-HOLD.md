# Anchor V2 final disposition — HOLD, accepted #1412 restored

**HOLD, no accepted patch number.** Exact source-reviewed/native-equivalent candidate significantly reduced actual isolated native geometry queries and phase work; integrated actual fixed-scroll repeated timing did not establish ordinary no-regression and showed slower direction. Root explicitly decided final HOLD and exact restoration. No microtuning/third repeat, no publication, no product change remains. The repeated measurements do not prove causal code regression under broad host/async variation, but insufficient evidence for this campaign's no-regression acceptance gate.

## Identity / preceding GO evidence

- Candidate SHA `813f2bb674d7ba983def48cc47d7ccae83299432661a3db59227aad6edae345e`, stable patch-id ff45a4a8db68653b4461515117e0bb6cdcce005e, one private list.rs method/helper/unit, direct clean HEAD independent. Source proof and exact isolated native parity/timing `REPORT.md` SHAcae5f795a86318fc5da1276e138221e035ea2fe4ef014e12c844c1afa11f766b. Native156 exact geometry comparisons, 288 source matrix, held mutable rows empty/excluded; isolated351 runs. Actual N origin FFI reads→1 (N row reads remain), n60 phase16.93/17.15→11.31µs, n12048.85/38.51→28.02µs, n24089.81/87.27→53.24µs, all9 wins in those controls. Empty/excluded +12–16ns fixed overhead disclosed, nominal native zero-height control actually eligible1; source unit true zero/NaN. No whole-app acceleration inferred.
- Actual native integration `REPORT-integrated.md` SHA61be822160d87d5477267a57fe924fd2cee06b4f3ed098dd3653dbac14effcce: locked offline one-job build 5m21s, exact fresh B SHA ae961a4b9bd77acc75e47cb9a6094ca96d5f56ab951a612cf4c22d07ba90aee1, selected 12/12 actual native tests PASS (away/head/tail remount, selection, page, resize, short/empty lifecycle, stream reflow, plugin, tabs cleanup). No extra unit rebuild and no failures. Exact baseline A accepted #1412 SHA60d094b7b558895cf07141eaa4b534a6fbde62d53c55a3b5ca020f3ba14b772a. Only Anchor source difference; HEAD/lock/pins unchanged.

## Actual same-composition scroll A/A/B (all 63 processes kept)

Actual ignored `perf::scroll`: 403 fixed commands, synthetic exact 500 messages/5000 parts fixture, existing counting allocator for Rust allocation metrics, unoptimized native headless, no per-step app.text capture, no allocation site sampling. Each fresh private HOME/XDG/TMP and CPU8 exclusive, exact A/B binary hash verified. First run9 rotating A0/A1/B triples (27/27 exit0 and correct403 units) then one requested same-artifact repeat12 balanced rotating triples (36/36 exit0 and correct403 units). No changed workload/source/ELF/extra instrumentation, only repeat runner output dir + range9→12 (SHA054c9d14…; first runner7ba0de68…). No failures or omitted/outlier-filtered runs. Exact raw hash all63 checked. Native functional screen/anchor tests separate from performance scenario, frame count/actual loaded row count/anchor invocation count not published by perf::scroll; no assertion of frame-level workloads identical, no user50k/real desktop/GPU/PSS claim. `instructions` null. Metrics caveats: bytes are cumulative allocation traffic; peak/kept measured Rust live phase fields, all_peak separate, not resident/native/PSS; wall/CPU from same phase.


### actual-perf-scroll-ab (9 triples)

|Metric|A0/A1/B medians|Paired A/A|B/A0 / B/A1 (wins each)|
|---|---:|---:|---:|
|cpu_ms|2063.737/2026.334/2112.432|1.0315|1.0649/1.0646 (3/3)|
|wall_ms|2145.801/2118.768/2180.548|1.0375|1.0571/1.0583 (3/3)|
|allocations|203099/203097/216560|1.0000|1.0000/1.0000 (5/1)|
|bytes|53397135/53396951/55367710|1.0000|1.0000/1.0000 (5/2)|
|peak|3356469/3356469/3356469|1.0000|1.0000/1.0000 (2/0)|
|kept|872417/872417/870641|1.0006|1.0000/1.0000 (3/4)|
|all_allocations|218663/217815/229521|0.9956|1.0000/1.0073 (5/2)|
|all_bytes|59157683/59013882/59935936|0.9959|0.9991/1.0069 (5/2)|
|all_peak|4861096/4861096/4861096|1.0000|1.0000/1.0000 (2/0)|
- cpu_ms: A/A range 0.710–1.374, B/geomean(A0,A1) median 1.0016 (4/9 wins). B above both 4/9, below both 1/9. Rotation B as third/second/first symmetric medians 1.002/1.294/0.906. Secondary descriptive, all runs retained.
- wall_ms: A/A range 0.698–1.372, B/geomean(A0,A1) median 1.0157 (4/9 wins). B above both 4/9, below both 1/9. Rotation B as third/second/first symmetric medians 1.016/1.317/0.891. Secondary descriptive, all runs retained.
Allocation cluster ≥210k Rust allocations counts A0/A1/B = 4/3/5 per 9. Two clusters reflect observed counts, not proof exact frames or allocation attribution. No run removed; paired measured allocation metrics near1 in both batches.

|Pair|Rotated invocation labels|Alloc cluster A0/A1/B (H≥210k)|CPU ms A0/A1/B|
|---:|---|---|---:|
|0|A0,A1,B|HLH|1523.647/1715.075/2791.316|
|1|A1,B,A0|LHH|2760.175/2026.334/2111.538|
|2|B,A0,A1|LLL|2063.737/2652.900/1869.528|
|3|A0,A1,B|HLL|2799.805/2930.482/2869.014|
|4|A1,B,A0|HLH|3038.790/2158.959/3313.375|
|5|B,A0,A1|LHL|1545.219/1593.855/2108.887|
|6|A0,A1,B|LLL|1770.876/2432.674/1885.820|
|7|A1,B,A0|LHH|1831.380/1583.673/2610.519|
|8|B,A0,A1|HLH|2741.235/1984.170/2112.432|

### actual-perf-scroll-repeat (12 triples)

|Metric|A0/A1/B medians|Paired A/A|B/A0 / B/A1 (wins each)|
|---|---:|---:|---:|
|cpu_ms|2426.070/1945.374/2627.620|0.8514|1.0209/1.2880 (6/4)|
|wall_ms|2447.523/2028.222/2682.287|0.8526|1.0503/1.2721 (6/4)|
|allocations|216560/216560/203099|1.0000|1.0000/1.0000 (6/5)|
|bytes|55367710/55367710/53396951|1.0000|0.9995/1.0000 (6/5)|
|peak|3356469/3356469/3356469|1.0000|1.0000/1.0000 (1/0)|
|kept|870645/870641/872417|1.0000|1.0000/1.0000 (2/2)|
|all_allocations|229521/229521/218530|1.0000|0.9945/1.0000 (8/6)|
|all_bytes|59935936/59935936/59173092|0.9996|0.9950/0.9996 (8/6)|
|all_peak|4861096/4861096/4861096|1.0000|1.0000/1.0000 (1/0)|
- cpu_ms: A/A range 0.437–1.759, B/geomean(A0,A1) median 1.1102 (6/12 wins). B above both 6/12, below both 4/12. Rotation B as third/second/first symmetric medians 1.248/1.343/0.888. Secondary descriptive, all runs retained.
- wall_ms: A/A range 0.432–1.738, B/geomean(A0,A1) median 1.1008 (6/12 wins). B above both 6/12, below both 4/12. Rotation B as third/second/first symmetric medians 1.242/1.329/0.894. Secondary descriptive, all runs retained.
Allocation cluster ≥210k Rust allocations counts A0/A1/B = 7/7/5 per 12. Two clusters reflect observed counts, not proof exact frames or allocation attribution. No run removed; paired measured allocation metrics near1 in both batches.

|Pair|Rotated invocation labels|Alloc cluster A0/A1/B (H≥210k)|CPU ms A0/A1/B|
|---:|---|---|---:|
|0|A0,A1,B|HHH|2272.065/1735.563/9325.394|
|1|A1,B,A0|LHH|2734.859/1701.222/3125.761|
|2|B,A0,A1|HHH|4324.513/1889.404/2569.042|
|3|A0,A1,B|HHL|2629.240/1875.416/3509.391|
|4|A1,B,A0|LLL|2114.389/3719.882/1512.891|
|5|B,A0,A1|HHL|1948.516/1956.909/3495.692|
|6|A0,A1,B|LLL|2189.435/1738.804/1785.103|
|7|A1,B,A0|HLL|1703.308/1962.304/2386.677|
|8|B,A0,A1|HLL|2580.076/2712.382/2319.197|
|9|A0,A1,B|LHH|3187.638/3025.873/2686.199|
|10|A1,B,A0|HLH|2252.281/1933.839/2880.073|
|11|B,A0,A1|LHL|6699.084/5655.806/2391.361|

Interpretation: first CPU pair ratios B/A0=1.0649 and B/A1=1.0646, 3/9 wins each; wall ~1.057/1.058. Repeat CPU B/A0=1.0209 and B/A1=1.2880, 6/12 and4/12 wins; wall1.0503/1.2721. Repeat symmetric B/geomean CPU1.1102 and wall1.1008 (all runs retained), 6/12 slower than both,4/12 faster than both. Repeat AA broad .437–1.759 CPU; B first order median symmetric .888 vs second1.343 and third1.248 (4 each). Pair0 B CPU9325ms despite same allocation cluster; pair11 A0 CPU6699ms/A1 5656ms, both retained. Same allocation cluster comparisons in repeat still mixed B/A0 median .765 (6 pairs), B/A1 1.121 (8 pairs), not controlled frame parity and not used to exclude measurements. Repeat B high allocation cluster occurred *less* often (5/12 vs A0/A1 7/12), paired churn medians ~1; retained heap and peaks medians unchanged (single B peak3446837 vs3356469 usually), no stable memory gain/loss. Broad host/process/async timing noise evident, no exact causal diagnosis, but repeated slower direction and no strict ordinary scroll non-regression → HOLD, despite positive independent native geometry phase. No whole-scroll speed claim, no additional code tuning.

## Restoration confirmed

After explicit coordinator HOLD/restore instruction, reverse checked and reversed **only exact** Anchor V2 from isolated cumulative source. Accepted #1412 source HEAD ce0fb189766649bf7780018b6e11c98e517b1fb9, cumulative diff SHA2537c24cad2e2b9f3f4132933d606fb49611b09f5c6c3dcd5b3ff9a52cfb3347, list pre SHAf582ca94e26ce528c9e6b6bc7b331c684a8ebd5aa4e31eea156ce41f20657766, other-path diff052f2dc93a84fc3dbcea322209616e713c01d1174b1f934d85ed238ff6af5d04, Cargo.lock09771dfa222e7ebdd07d001c254871ce5e83a7992c5b4be0cc0e7ee5bd36f5c1 all exact. A SHA60d094b7 restored original target path by same-device move. B SHAae961a4b preserved by same-device move outside target at `<RESTORED_ROOT>/tui-anchor-hold-candidate-ae961a4b/all-18bb3e768445bcff`; no duplicate/deletion. Restore proof `restore-1412-proof.log` SHA db43a7edfa52b2408a2254db52b82672169dc7e0035b7247993369dc168ba8ea. Auxiliary build rlibs not asserted to reflect restored source; exact accepted A executable verified, no further compile/timing. Candidate patch/isolated fixture/native logs/all63 raw timing logs preserved. Root informed RESTORE_DONE. No pending source or acceptance/number/publication.

Evidence SHA256:
- `candidate.patch` `813f2bb674d7ba983def48cc47d7ccae83299432661a3db59227aad6edae345e`
- `REPORT.md` `cae5f795a86318fc5da1276e138221e035ea2fe4ef014e12c844c1afa11f766b`
- `REPORT-integrated.md` `61be822160d87d5477267a57fe924fd2cee06b4f3ed098dd3653dbac14effcce`
- `run-perf-scroll-ab.py` `7ba0de68824a5f26e1dddf13a252e1103282f846203034991bf76a5ea485a7fb`
- `run-perf-scroll-repeat.py` `054c9d14db8bcb6dc29d0fccb909b45d04a82a60a7ba1995c92df26b464952cf`
- `actual-perf-scroll-ab/results.json` `4acc1bb6226e1043397219aa272262f7f4e690f3f7d4f87ff914331d69ed97b9`
- `actual-perf-scroll-ab/summary.json` `19e4a19444f5b6e0e4ba41a5adc75d1ed67270d816a89b41739c495656609b96`
- `actual-perf-scroll-driver.log` `7d549f94b40162c639000091cb309dcbff66d662233ac34ba6a845bf8e49ba4f`
- `actual-perf-scroll-repeat/results.json` `d2e705039d9c46d1249f01e861f0451c41ff91f589613d62e09e40d8476c66f9`
- `actual-perf-scroll-repeat/summary.json` `ecd4891cf529fb84de954c3095286d0c5abf51d0673af95861e7ea361a2695c4`
- `actual-perf-scroll-repeat-driver.log` `3278ff54b3e4f3572ccf9329678cab938f87532dbdeb745b1476c517daaff416`
- `restore-1412-proof.log` `db43a7edfa52b2408a2254db52b82672169dc7e0035b7247993369dc168ba8ea`
