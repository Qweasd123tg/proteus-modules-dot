# HOLD: complete-order picker phase, product V1 / fixture V2

**No patch count, no native/application/render claim.** Exact clean Desktop base c7b0e3d525535edc74eb17daf7a584e51366251c, sole picker path 4a0d7313→fc984287, patch SHA 16b138f9c307781dc4be12b334e3db5cbf9079f9b9bcdc1e2284bbf6823547fa, patch-id 46bd369bb124cec18db0dd5b61341ad68235bf61. Source peer GO; forward/reverse clean snapshot verified. No app source edited, no Cargo, no pin or IPC change. Actual complete visual order and legal catalog producer documented in SOURCE-REPORT.md; fixture-V2 scope in FIXTURE-V2.md.

## Exact execution
- Exact source manifest f7546306d46d97af04f4f3af8b6081dc3b47841e12a34267afaabcfe668f4495, fixture manifest 124292c4314cddaf7e425a186668fc79d3d19b98cbdf87d8d5033b5ead85252e, existing 20 pinned dependency closure e092f241…, one stripped-profile isolated rustc -O/CGU1 link per mode. System ELF bd98a85d… (1,041,232B), native rustc exit0, wrapper post-format error after recorded successful link; hash independently verified and recorded without relink. Counting ELF 9689589b… (1,052,880B), minimally corrected separate launcher exit0. Both original link logs/resources preserved. These are isolated sort ELFs, not whole Desktop opt-level=s/CGU16.
- Run-phase script 9c52d6b1… under exact own CPU5 monitor BENCH-PLAN0ef2291b…, all 22 same-byte parity rows (both Desktop tuple and actual extracted Offer + pinned ModelOption), exact ordered model payload/route identity, hidden projection and serialized prefs, package size validation. 44 groups × 9 balanced fresh A/B/A, B/A/A, A/A/B triples = 1188 timing rows; 88 Counting rows. All per-group output hashes and model/package bytes exact across every row; cardinalities/reps/order/alloc-balance and requested peak invariants verified. Each row timed original prepared catalog sort only, CPU thread clock and wall; setup, input copies, reference, output check and JSON outside timer. Counting-only allocator counters, System timing noninstrumented. Full run exit0 at93.152s, no guard stop; workspace min623,566,848B, tmp328,433,664B, MemAvailable4,645,167,104B. No further timing, native tests pending and not justified under HOLD.
- Each pair A is geometric mean of its two same-System old drives, B is candidate. Each group table has median A and median B per sort in µs and median of the 9 individual B/A ratios; A/A is median per-pair max(A1,A2)/min(A1,A2), not a confidence interval. Separate ratio and absolute medians need not divide exactly. Wins means B<geometric A; below/above means less/greater than both controls. Counting numbers are exact requested operations/bytes per sort (not actual OS resident memory); peak is largest requested live byte delta above prepared baseline within the phase. All 88 rows end with same requested live bytes as start, no retained allocation delta.

## Conditional full-order improvement
Actual saved reorder can cover all current IDs; no measured user prevalence. 1024 reversed rank (package 17,378B): Desktop CPU1182.95→128.83µs, paired ratio0.111, all9 below both controls (A/A1.151). Offer CPU1180.32→113.20µs,0.096, all9. Same aligned order, superset with retired ID, duplicate tie, 128/129 threshold groups all9 wins under both payload shapes. Near-cap 1024 legal serialized order package **61,496B**: Desktop CPU1256.46→198.73µs (0.158, AA1.078), Offer1345.97→216.80µs (0.160, AA1.200), both all9. Actual complete-case sort allocation 5→2 requests/sort; Desktop125,276→67,600B requested, extra peak92,176→67,600B; Offer133,468→67,600B, extra peak100,368→67,600B. Peak requested scratch reduction ≈24.0/32.0KiB per sort, not PSS or app RAM.

## Ordinary/stale gate fails
Small 4/12, 127 boundary, absent, sparse, missing-one controls show mostly A/A noise with unchanged requested allocation counts/bytes. But an old saved rank can legitimately become stale when the provider replaces a model. The source candidate builds the last-wins rank before the old version sort and runs an additional coverage scan on the same-size/overfull stale case. Reverse check has legal late and early miss; measured costs are not a source-only estimate:
- Near-cap stale head (package61,451B, worst reverse membership): Desktop CPU1166.06→1461.53µs, **paired1.240, AA1.104,0/9 wins,7/9 above both**. Wall1.241. Offer CPU1217.42→1554.40µs paired1.129 AA1.253,2/9 wins, wall1.289. Requested scratch unchanged. Compounded median ratio and separate median values disclosed in all-group data.
- Ordinary 1024 stale tail (17,369B, early reverse miss): Desktop CPU1085.31→1315.35µs, **paired1.136, AA1.090,2/9 wins,7/9 above both**; wall1.138. Offer same case CPU0.902 and opposite direction; codegen/order/noise possible contributors beyond the one lookup, cannot attribute exact cause from these counters alone.
- Offer 1024 stale middle CPU1.092/AA1.085,3/9 wins,5/9 above both; ordinary stale-head CPU1.114/AA1.162. Other partial/near-cap stale-tail/missing-one controls variable; no blanket regression or acceleration claim.
- The complete-order conditional win is substantial but does **not** clear the strict no-material ordinary/fallback regression gate. HOLD, no publication merge/count, no native/app work, no further timing authorized.

## Possible future architectural alternative (not staged)
Instead of full coverage scan followed by the original TWO stable sorts on stale cases, one stable cached key could combine explicit rank with original version-family order: ranked item key uses unique last-wins rank (equal IDs preserve incoming ties); unranked item key uses MAX then first-seen family index and descending numeric version. Family map MUST come from the complete original incoming slice including ranked siblings. This can remove the second stable sort for fallback instead of paying extra lookup plus both old operations. Requires source proof, full ordinary controls, and new grant; no source changes made for it. Do not simply retune the threshold or hide stale controls.

## Complete table
| Shape | Case | CPU A→B µs | B/A · A/A | Win/below/above | Wall A→B µs | B/A · A/A | Win/below/above | Allocs/sort | Requested B/sort | Requested extra peak B |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| desktop | small4-absent | 0.82→0.76 | 0.826/1.216 | 7/5/1 | 0.82→0.76 | 0.826/1.216 | 6/5/1 | 4→4 | 162→162 | 162→162 |
| desktop | small4-full | 1.50→1.63 | 0.993/1.184 | 5/3/3 | 1.50→1.63 | 0.993/1.185 | 5/3/3 | 5→5 | 378→378 | 216→216 |
| desktop | small12-partial | 8.64→8.28 | 1.047/1.151 | 4/4/3 | 8.64→8.28 | 1.046/1.151 | 4/4/3 | 8→8 | 668→668 | 448→448 |
| desktop | 127-full | 288.98→268.89 | 1.000/1.081 | 5/3/2 | 289.02→268.93 | 0.980/1.081 | 6/3/2 | 12→12 | 17036→17036 | 11496→11496 |
| desktop | 128-full | 154.81→16.98 | 0.125/1.306 | 9/9/0 | 174.49→17.02 | 0.126/1.159 | 9/9/0 | 5→2 | 15964→8464 | 11536→8464 |
| desktop | 128-stale-head | 145.53→146.21 | 0.957/1.337 | 5/3/2 | 145.57→146.24 | 0.927/1.337 | 5/3/2 | 5→5 | 15964→15964 | 11536→11536 |
| desktop | 128-stale-tail | 121.92→136.72 | 1.101/1.253 | 4/2/4 | 121.96→136.76 | 1.102/1.252 | 4/2/4 | 5→5 | 15964→15964 | 11536→11536 |
| desktop | 129-full | 138.41→18.04 | 0.135/1.273 | 9/9/0 | 140.66→18.06 | 0.131/1.280 | 9/9/0 | 5→2 | 16036→8480 | 11576→8480 |
| desktop | 1024-full | 1182.95→128.83 | 0.111/1.151 | 9/9/0 | 1205.12→128.99 | 0.107/1.177 | 9/9/0 | 5→2 | 125276→67600 | 92176→67600 |
| desktop | 1024-aligned | 1121.33→139.16 | 0.130/1.086 | 9/9/0 | 1121.48→139.32 | 0.130/1.086 | 9/9/0 | 5→2 | 125276→67600 | 92176→67600 |
| desktop | 1024-superset | 1141.97→163.57 | 0.114/1.194 | 9/9/0 | 1226.70→164.63 | 0.114/1.195 | 9/9/0 | 5→2 | 125276→67600 | 92176→67600 |
| desktop | 1024-absent | 785.80→700.23 | 0.935/1.134 | 6/5/3 | 786.03→700.44 | 0.935/1.134 | 6/5/3 | 3→3 | 33100→33100 | 32984→32984 |
| desktop | 1024-sparse | 1094.50→972.46 | 0.936/1.138 | 7/5/1 | 1094.67→972.61 | 0.936/1.137 | 7/5/1 | 5→5 | 86876→86876 | 53776→53776 |
| desktop | 1024-missing-one | 1053.95→1016.82 | 1.069/1.289 | 3/2/5 | 1054.12→1017.01 | 1.057/1.288 | 3/2/5 | 5→5 | 125276→125276 | 92176→92176 |
| desktop | 1024-stale-head | 1119.69→1048.73 | 0.996/1.169 | 6/3/2 | 1173.08→1048.91 | 0.873/1.171 | 6/3/2 | 5→5 | 125276→125276 | 92176→92176 |
| desktop | 1024-stale-middle | 971.43→1018.99 | 0.851/1.106 | 6/6/3 | 971.76→1019.11 | 0.851/1.106 | 6/6/3 | 5→5 | 125276→125276 | 92176→92176 |
| desktop | 1024-stale-tail | 1085.31→1315.35 | 1.136/1.090 | 2/0/7 | 1085.51→1315.47 | 1.138/1.090 | 2/0/7 | 5→5 | 125276→125276 | 92176→92176 |
| desktop | 1024-duplicates | 1140.67→135.30 | 0.139/1.184 | 9/9/0 | 1146.11→135.44 | 0.139/1.184 | 9/9/0 | 5→2 | 125276→67600 | 92176→67600 |
| desktop | 1024-near-cap | 1256.46→198.73 | 0.158/1.078 | 9/9/0 | 1256.59→199.13 | 0.158/1.077 | 9/9/0 | 5→2 | 125276→67600 | 92176→67600 |
| desktop | 1024-near-cap-stale-head | 1166.06→1461.53 | 1.240/1.104 | 0/0/7 | 1166.31→1508.85 | 1.241/1.104 | 1/0/7 | 5→5 | 125276→125276 | 92176→92176 |
| desktop | 1024-near-cap-stale-tail | 1472.70→1292.83 | 1.027/1.112 | 4/4/5 | 1472.84→1292.99 | 1.026/1.112 | 4/4/5 | 5→5 | 125276→125276 | 92176→92176 |
| desktop | 1024-near-cap-missing-one | 1460.12→1555.43 | 0.869/1.232 | 7/3/2 | 1460.38→1555.61 | 0.912/1.232 | 7/3/2 | 5→5 | 125276→125276 | 92176→92176 |
| offer | small4-absent | 0.83→0.81 | 1.083/1.247 | 4/3/4 | 0.83→0.81 | 1.083/1.247 | 4/3/4 | 4→4 | 162→162 | 162→162 |
| offer | small4-full | 1.36→1.35 | 0.921/1.439 | 5/4/3 | 1.36→1.35 | 0.921/1.439 | 5/4/3 | 5→5 | 378→378 | 216→216 |
| offer | small12-partial | 8.32→7.71 | 0.889/1.249 | 7/4/2 | 8.33→7.71 | 0.889/1.249 | 7/4/2 | 8→8 | 668→668 | 448→448 |
| offer | 127-full | 283.83→265.57 | 1.008/1.220 | 3/2/2 | 284.05→265.59 | 1.008/1.220 | 3/2/1 | 12→12 | 19068→19068 | 12512→12512 |
| offer | 128-full | 136.52→13.59 | 0.108/1.190 | 9/9/0 | 136.55→13.61 | 0.108/1.189 | 9/9/0 | 5→2 | 16988→8464 | 12560→8464 |
| offer | 128-stale-head | 134.57→115.70 | 0.839/1.191 | 8/7/1 | 134.61→115.73 | 0.912/1.190 | 7/6/2 | 5→5 | 16988→16988 | 12560→12560 |
| offer | 128-stale-tail | 131.81→137.68 | 0.927/1.077 | 5/4/3 | 131.85→137.72 | 0.927/1.077 | 5/4/3 | 5→5 | 16988→16988 | 12560→12560 |
| offer | 129-full | 126.38→14.28 | 0.114/1.186 | 9/9/0 | 126.42→14.31 | 0.114/1.186 | 9/9/0 | 5→2 | 17068→8480 | 12608→8480 |
| offer | 1024-full | 1180.32→113.20 | 0.096/1.277 | 9/9/0 | 1180.62→121.00 | 0.096/1.277 | 9/9/0 | 5→2 | 133468→67600 | 100368→67600 |
| offer | 1024-aligned | 1089.75→118.09 | 0.106/1.245 | 9/9/0 | 1090.00→118.22 | 0.106/1.245 | 9/9/0 | 5→2 | 133468→67600 | 100368→67600 |
| offer | 1024-superset | 1160.86→111.56 | 0.109/1.139 | 9/9/0 | 1163.63→111.71 | 0.109/1.139 | 9/9/0 | 5→2 | 133468→67600 | 100368→67600 |
| offer | 1024-absent | 758.14→754.68 | 0.961/1.095 | 5/3/4 | 758.30→763.65 | 0.961/1.095 | 5/3/4 | 3→3 | 33100→33100 | 32984→32984 |
| offer | 1024-sparse | 1185.38→990.78 | 0.896/1.156 | 6/5/2 | 1185.65→990.93 | 0.897/1.155 | 6/5/2 | 5→5 | 95068→95068 | 61968→61968 |
| offer | 1024-missing-one | 1056.76→1067.53 | 0.862/1.207 | 7/4/2 | 1058.69→1067.64 | 0.860/1.211 | 7/5/2 | 5→5 | 133468→133468 | 100368→100368 |
| offer | 1024-stale-head | 1095.32→1286.11 | 1.114/1.162 | 3/2/6 | 1095.69→1286.27 | 1.110/1.162 | 3/2/6 | 5→5 | 133468→133468 | 100368→100368 |
| offer | 1024-stale-middle | 928.72→1041.25 | 1.092/1.085 | 3/2/5 | 928.85→1041.36 | 1.092/1.085 | 3/2/5 | 5→5 | 133468→133468 | 100368→100368 |
| offer | 1024-stale-tail | 1110.85→981.19 | 0.902/1.165 | 8/7/1 | 1110.97→981.31 | 0.902/1.170 | 8/7/1 | 5→5 | 133468→133468 | 100368→100368 |
| offer | 1024-duplicates | 1004.66→137.28 | 0.136/1.205 | 9/9/0 | 1004.79→137.42 | 0.136/1.205 | 9/9/0 | 5→2 | 133468→67600 | 100368→67600 |
| offer | 1024-near-cap | 1345.97→216.80 | 0.160/1.200 | 9/9/0 | 1457.83→217.24 | 0.156/1.200 | 9/9/0 | 5→2 | 133468→67600 | 100368→67600 |
| offer | 1024-near-cap-stale-head | 1217.42→1554.40 | 1.129/1.253 | 2/0/4 | 1217.60→1554.53 | 1.289/1.253 | 2/0/4 | 5→5 | 133468→133468 | 100368→100368 |
| offer | 1024-near-cap-stale-tail | 1476.33→1224.80 | 1.001/1.157 | 4/4/3 | 1476.48→1225.30 | 1.001/1.149 | 4/4/3 | 5→5 | 133468→133468 | 100368→100368 |
| offer | 1024-near-cap-missing-one | 1348.22→1449.80 | 0.976/1.190 | 5/3/4 | 1348.46→1450.18 | 0.975/1.193 | 5/3/4 | 5→5 | 133468→133468 | 100368→100368 |
