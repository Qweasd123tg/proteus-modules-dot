# GPUI V1.1 visible path curve-hull packing — measured phase, native HOLD

Desktop base 413174aefabab1876ab9712aee37a784cf59a40e, product path vendor/gpui-fast/src/scene.rs, baseline blob 0aebf9e25c73cef178920e52c3673548472120e0, candidate fcbad52c0fa02896f61815bb71c4e100a93ea35d, source patch SHA-256 68db88ca6edbd78909264b8f77db7f3b7c9c9f43e658885b9389ef6267561bb6. Exact 2,390B patch matches strict forward/reverse splice, one file only; no new dependencies or pins.

**Phase GO for next native correctness gate, not accepted product or application speedup.** Existing binner concatenates curve spans in tile order; clipping shares backing table. V1.1 copies contiguous first-to-last visible hull only where a positive-count tile exists; retains internal gaps, and falls back to original full copying for empty lists, all-zero lists (including disjoint), full hull and invalid/unrepresentable bounds. Paint/tile geometry and accessible per-tile curve records stay identical; only rebased indices differ. Source Arc and its retention unchanged. No new product unsafe.

## Actual experiment and evidence

Host projected real-binner packing only: actual pinned path_winding, snap, clipping and packing source; exact repr and field definitions and 40/56/112B stride assertions; non-layout traits omitted, tiny arithmetic projection, valid generated closed monotone contours, not a native GPUI renderer. 26 qualified cases, real binner outputs and fields, no fabricated tiles. Geometry setup excluded. Separate System timing and Counting allocators; new timing-only handshake keeps loop unchanged, cold alloc/drop or warm reused output, Instant wall loop and live child CPU bracket READY/START/DONE/END. CPU bracket includes start/read/wakeup and done formatting/flush, not pure function or whole process. CPU5/harness4; no GPU or app timing/PSS. Counting reports requested logical live bytes and peak after successful realloc, not RSS or allocator transient physical peak.

Independent reread verified all 109 frozen input/source/ELF/build/proof file identities, every stage complete/raw digest, 104 qualification rows, 1,404 timed rows (702 cold, 702 warm), 416 counting rows (208 each), all 1,820 measured rows exact schedule/cleanup/semantic digest/rebased output lengths, raw witness within arm matched independently frozen qualification. Qualification witness constrained by actual source formula and possible last sign/index; no claim prior semantic parity alone revealed raw offsets. All CPU deltas from same owned negative process clock, cleanup rc0/no live children/no stderr. COUNT raw lines and base/held/drop/capacity arithmetic verified, 4/4 records per arm/case/mode identical for measured fields, drop returns exact pre-output baseline. All warm allocation requests and requested additional peak exactly zero: only preallocated output capacity differs. No output-capacity increase in any case. Both independently linked exact System ELFs list and parity byte-identical to prior arm proof.

Timing System A 4,619,240B SHA da589b541a6f0bba728859fb94c059a52c197b5fe1b083f95a6b24e3cc8065a6; B 4,619,928B SHA aac8b350cb41587fb7e20e37d0339864005c589e31a17f6aa07d1e9fe62e6f36. Counting A SHA b6aa642c2a05e4945f9955e8228da10d270fbfc28aa83b72790480145bb2751a; B 2e24be510ed66935a826a71e68b81806ac86639530a879c30494dea469aaa108. List SHA 0177424839844d9c5b3063ea15e0ed65744ce9b560750626449b61a498ba088c; parity A fe081a847eadd9710f77904deb6a2e4829c80af4da815047059f7a8e44b76e5c, B e911be4f87973f78cc967f6708b6a3d913af01d08fcbf5bc3f889bbbb8b609d6 (same semantic fields, only output curve count varies). Runner19,977B SHA6951b18cabc50ee92a1916132bbb5e7cfe8f058c4445fe7cc1a14ab82dc1c705, immutable input manifest18,352B SHA79f9373fbd35568765cbd35d6147b25c17bf1894a3dd2cee71a443962ad64999; timing main15,821B SHA19e63cb863ed4585ba8454b7d06fe8c16b1c581cf0739efae17c58e8ee2fc9d6. Counting original main14,536B SHA343b6c4bdac66efa1adcf547343a6926fa838fa6328fd92ab7e0ede75485d4fd. Real binner prefix28,067B SHA9f3dca5310501641e2c8c1696e998bf70bcb87e5e8fa54c8005aa51aa124f89e, type projection9,761B SHA275013fe2c5559fa54cf035e04d6f1e71bcd6c230befc9ea53253cab389dbf02. Compiler Rust1.100.1, edition2024 -O, one codegen unit, exact log0.4.34 archive SHA f9f8bd3e56ce4dfc153cf470fffbfa98c7620958b312ca5c3a4b8d5181fd13c6, linked local log rlib SHA8b2d7ebf158dca443f9d5bae82d9b494bfb6f7675ead09b7c2f38cc214a8bfc6.

| Stage | Rows | Raw bytes | Raw SHA-256 | Completion SHA-256 |
|---|---:|---:|---|---|
| qualify | 104 | 102216 | bc395b4dfd988257ca38aec904a1e22a36c3606db7602aa9f00029cf485ab323 | 163efd888af6be0582599be1a48299473d176a1d0bfb98db75f0d3cebbaeaef9 |
| timing-cold | 702 | 692115 | 20b66ad5c720b284745f7d994008c2934982f6d9ae0ea430dc0823a5d7e05aa9 | b5a996fdadf25b4b31cff17b77c27a3897c5bffa17c890f02d52c7b569eaf30f |
| timing-warm | 702 | 691441 | c6f51dbc34fdea17b2f4fffe45683440977ed393173ebb5d2f8e646f2402bd2f | b9143e80ca88e1db0794964deffc99e11cd846c719e13d9a24d78ac0f02c2507 |
| counting-cold | 208 | 193554 | 35fb256a3ee4669d838e30cdb60b1d260590e5417d78ef2100ffab99b4674806 | a82383e6c4c948676b5d11580a946eae32bb34c424a9d3994c7bff8a6f81b571 |
| counting-warm | 208 | 189010 | e8efc86769e2de9a7c97f9cd053b4f45bdf56cde04ad4de64f1a381de27bced1 | f6f6676f2e3b34cfd831303ebc56f4b95dbcf9c885cd2501c9e1029749bcb1b2 |

## Actual machine code, read-only inspection

Exact System ELF nm -S -C shows main::pack address 0x1d9b0, A symbol 0x23b=571B and B 0x433=1075B, path_winding::bin 0x23b8=9144B in both. append_to inlined into pack. A 0x1da8f–0x1dac3 bulk copy uses full source length with 5×8=40 record stride, memcpy call. B 0x1da9a–0x1dae8 empty/full/u32/end guards; 0x1daf0–0x1db03 reads curve_count at offset8 stepping 56B until nonzero; fallback 0x1db28–0x1db48 copies original full table. Trim branch 0x1dc29–0x1dc4f computes source+40×first index and length40×(last.end−first), calls memcpy; 0x1dcb8 subtracts old first curve offset during tile rebase. Confirms runtime branch and reduced copy in actual optimized binary, no DCE of pack and no handwritten assembly. B larger hot symbol is an explicit tradeoff, not binary-size saving. Raw objdump -d -C --disassemble=main::pack output SHA A90c964fb8b3bef8e9cd3db82f0d44848bbbb48fc3befa7203b23e83769160ce2, B7e3f60ae8fff977a3da5b6c50623b6088430f89134b897990ccb1758f00221fe (tool output includes ELF label; not normalized). Native binary optimizer not tested.

## Timing: all cases

Each value is per append/sequence (batch time divided by fixed iterations). Raw medians A/B separate from paired statistic. Nine balanced A/A/B blocks (AAB/ABA/BAA ×3); A18, B9. Paired Δ = median across blocks of B/(mean of both A)−1 percent. A/A spread = median/max absolute A difference relative to mean. Wins/losses B strictly faster/slower than both A out of nine (middle omitted). Negative Δ improves. Units µs per operation, not full-app or GPU.

### cold

| Case | CPU A→B µs | paired Δ% | A/A med/max % | wins/losses | wall A→B µs | paired Δ% | A/A med/max % | wins/losses |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| icon-full | 0.060→0.061 | 1.94 | 8.08/32.13 | 1/4 | 0.059→0.060 | 2.72 | 4.57/32.01 | 2/5 |
| curved-full | 0.103→0.105 | 3.05 | 14.48/21.03 | 2/5 | 0.100→0.102 | 3.49 | 15.81/20.93 | 2/5 |
| rectangle-full | 0.083→0.085 | -1.37 | 2.51/6.26 | 4/3 | 0.079→0.082 | -0.81 | 4.95/18.11 | 3/3 |
| rectangle-mask | 0.080→0.078 | -0.18 | 7.29/33.02 | 3/4 | 0.077→0.075 | 2.16 | 7.10/33.72 | 3/4 |
| large-full | 103.131→107.241 | 3.72 | 3.84/17.08 | 3/5 | 102.644→106.774 | 3.69 | 3.92/17.02 | 2/5 |
| large-prefix | 83.149→0.314 | -99.63 | 5.91/16.43 | 9/0 | 83.065→0.246 | -99.71 | 5.90/12.97 | 9/0 |
| large-suffix | 82.724→0.245 | -99.71 | 3.07/8.66 | 9/0 | 82.650→0.202 | -99.76 | 3.06/8.70 | 9/0 |
| large-interior | 83.638→0.309 | -99.63 | 3.24/9.05 | 9/0 | 83.570→0.246 | -99.71 | 3.19/9.04 | 9/0 |
| large-gap | 84.336→15.900 | -81.58 | 6.58/25.93 | 9/0 | 84.110→15.732 | -81.80 | 6.70/25.96 | 9/0 |
| large-edge-full-hull | 88.985→90.540 | -1.66 | 7.44/46.95 | 3/2 | 88.471→90.063 | -1.76 | 7.57/64.42 | 3/2 |
| empty-backed | 89.309→89.664 | 0.33 | 7.65/38.08 | 1/2 | 88.963→89.349 | 0.44 | 7.67/38.13 | 1/2 |
| zero-one | 0.936→0.941 | -0.64 | 14.66/114.02 | 1/2 | 0.849→0.854 | 0.35 | 4.90/112.07 | 3/3 |
| zero-gap | 0.921→0.933 | 0.51 | 7.63/74.87 | 0/3 | 0.853→0.862 | 0.03 | 5.29/77.45 | 2/4 |
| zero-prefix24 | 1.008→0.969 | -2.86 | 8.48/19.94 | 5/3 | 0.925→0.893 | -2.98 | 7.65/19.99 | 5/3 |
| zero-positive-mix | 0.937→0.843 | -11.48 | 6.60/44.18 | 7/1 | 0.870→0.761 | -12.36 | 6.58/42.26 | 7/1 |
| translated | 84.699→0.303 | -99.65 | 1.54/6.90 | 9/0 | 84.644→0.237 | -99.72 | 1.57/6.92 | 9/0 |
| repeated-clipping | 83.031→0.229 | -99.72 | 3.02/11.06 | 9/0 | 82.952→0.176 | -99.78 | 3.61/11.09 | 9/0 |
| empty-unbacked | 0.025→0.026 | 4.33 | 6.40/58.81 | 1/5 | 0.024→0.025 | 4.00 | 6.60/59.51 | 1/5 |
| mixed-012 | 183.828→92.869 | -50.51 | 5.07/25.46 | 9/0 | 183.432→92.461 | -50.60 | 5.18/25.52 | 9/0 |
| mixed-021 | 181.555→92.464 | -50.62 | 4.91/14.34 | 9/0 | 181.189→92.117 | -50.71 | 6.37/14.28 | 9/0 |
| mixed-102 | 183.985→94.630 | -47.75 | 4.99/78.54 | 9/0 | 183.546→94.125 | -47.87 | 5.03/78.59 | 9/0 |
| mixed-120 | 187.631→92.639 | -51.09 | 6.54/22.11 | 9/0 | 187.492→92.181 | -51.19 | 6.54/22.21 | 9/0 |
| mixed-201 | 181.343→95.394 | -47.74 | 5.84/14.65 | 9/0 | 181.027→95.040 | -47.85 | 4.41/14.73 | 9/0 |
| mixed-210 | 190.237→98.631 | -49.82 | 5.59/139.39 | 8/1 | 189.804→98.204 | -49.94 | 5.57/139.46 | 8/1 |
| mixed-no-positive | 95.956→91.563 | -2.89 | 11.13/20.22 | 3/1 | 95.364→91.064 | -3.00 | 10.47/17.64 | 3/1 |
| mixed-full-tail | 383.017→200.129 | -48.11 | 5.08/14.91 | 9/0 | 382.563→199.881 | -48.13 | 4.99/18.74 | 9/0 |

### warm

| Case | CPU A→B µs | paired Δ% | A/A med/max % | wins/losses | wall A→B µs | paired Δ% | A/A med/max % | wins/losses |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| icon-full | 0.017→0.018 | -8.12 | 19.32/75.64 | 1/3 | 0.016→0.017 | -6.06 | 20.33/78.73 | 1/3 |
| curved-full | 0.059→0.055 | -12.73 | 20.22/41.94 | 5/2 | 0.056→0.050 | -14.32 | 20.21/43.04 | 6/2 |
| rectangle-full | 0.039→0.044 | 3.06 | 16.80/36.33 | 2/4 | 0.036→0.040 | 3.89 | 16.86/38.46 | 2/5 |
| rectangle-mask | 0.035→0.036 | -9.45 | 10.54/45.63 | 4/1 | 0.031→0.030 | -9.23 | 18.05/51.80 | 4/2 |
| large-full | 93.607→97.468 | 0.96 | 3.32/20.12 | 1/3 | 92.891→97.179 | 1.02 | 3.12/20.20 | 1/4 |
| large-prefix | 79.807→0.193 | -99.76 | 4.18/29.09 | 9/0 | 79.699→0.141 | -99.82 | 4.21/29.01 | 9/0 |
| large-suffix | 80.941→0.171 | -99.79 | 3.42/76.69 | 9/0 | 80.839→0.122 | -99.85 | 3.39/69.15 | 9/0 |
| large-interior | 80.496→0.183 | -99.77 | 2.96/21.45 | 9/0 | 80.389→0.138 | -99.83 | 2.76/21.56 | 9/0 |
| large-gap | 78.773→15.171 | -80.49 | 7.09/9.84 | 9/0 | 78.599→14.835 | -80.68 | 7.16/9.87 | 9/0 |
| large-edge-full-hull | 84.743→84.164 | 0.60 | 5.21/26.37 | 3/3 | 84.225→83.765 | 0.61 | 4.47/26.36 | 3/3 |
| empty-backed | 82.127→82.712 | -5.07 | 17.01/37.26 | 1/1 | 81.721→82.202 | -4.93 | 20.69/37.10 | 1/1 |
| zero-one | 0.750→0.732 | -2.69 | 3.64/15.32 | 5/3 | 0.680→0.665 | -0.84 | 5.27/16.68 | 2/3 |
| zero-gap | 0.747→0.808 | 0.43 | 6.82/22.21 | 1/4 | 0.679→0.681 | -0.92 | 6.02/24.22 | 1/3 |
| zero-prefix24 | 0.840→0.892 | 4.02 | 6.86/57.61 | 0/6 | 0.757→0.819 | 5.10 | 6.83/63.10 | 0/6 |
| zero-positive-mix | 0.742→0.722 | -10.40 | 7.22/25.06 | 5/1 | 0.673→0.624 | -13.22 | 4.55/28.13 | 6/2 |
| translated | 80.253→0.187 | -99.76 | 4.56/13.05 | 9/0 | 80.140→0.139 | -99.83 | 4.59/13.02 | 9/0 |
| repeated-clipping | 82.020→0.178 | -99.78 | 7.26/38.94 | 9/0 | 81.913→0.113 | -99.87 | 7.25/38.98 | 9/0 |
| empty-unbacked | 0.009→0.010 | 9.16 | 7.70/43.50 | 3/5 | 0.008→0.008 | -0.26 | 5.78/47.35 | 1/4 |
| mixed-012 | 166.996→85.163 | -47.32 | 3.23/12.72 | 9/0 | 166.569→84.933 | -47.62 | 3.35/12.74 | 9/0 |
| mixed-021 | 168.938→90.533 | -46.38 | 4.41/29.31 | 9/0 | 168.445→90.305 | -46.03 | 4.38/29.42 | 9/0 |
| mixed-102 | 172.144→85.591 | -50.25 | 2.65/21.54 | 9/0 | 171.745→85.153 | -50.41 | 2.64/31.73 | 9/0 |
| mixed-120 | 167.207→86.256 | -49.69 | 2.72/13.88 | 9/0 | 166.864→85.796 | -49.84 | 2.94/13.89 | 9/0 |
| mixed-201 | 166.494→83.551 | -49.09 | 3.50/21.25 | 9/0 | 164.494→83.184 | -49.18 | 4.90/21.21 | 9/0 |
| mixed-210 | 166.891→87.292 | -48.73 | 5.20/7.24 | 9/0 | 166.350→86.888 | -48.82 | 5.17/7.35 | 9/0 |
| mixed-no-positive | 81.893→82.624 | 0.24 | 2.01/20.48 | 3/4 | 81.480→82.139 | 0.21 | 2.15/19.02 | 4/4 |
| mixed-full-tail | 177.534→94.383 | -46.85 | 2.04/5.75 | 9/0 | 177.108→93.998 | -46.99 | 2.05/5.79 | 9/0 |

## Allocator and logical payload, all cases

Logical output curve bytes follow exact records ×40. Cold requested peak/held output capacity bytes are equal in each actual record (capacity of all three Vecs, not only curves); total realloc requests may be larger. Warm additional requested peak and allocation requests exactly zero throughout, warm retained capacity equals corresponding cold retained output capacity. All cold/warm drop baseline exact. Cold measured allocation fields identical in all four repeats per arm; warm same. Caps means paints/curves/tiles elements.

| Case | Actual curve count A→B | cold peak/held bytes A→B (also warm held) | cold allocation calls A→B | total requested bytes A→B | retained caps A→B |
|---|---:|---:|---:|---:|---|
| icon-full | 4→4 | 832→832 | 3→3 | 832→832 | 4/4/4→4/4/4 |
| curved-full | 19→19 | 2216→2216 | 3→3 | 2216→2216 | 4/19/18→4/19/18 |
| rectangle-full | 12→12 | 1432→1432 | 3→3 | 1432→1432 | 4/12/9→4/12/9 |
| rectangle-mask | 12→10 | 1264→1184 | 3→3 | 1264→1184 | 4/12/6→4/10/6 |
| large-full | 26200→26200 | 1182904→1182904 | 3→3 | 1182904→1182904 | 4/26200/2401→4/26200/2401 |
| large-prefix | 26200→90 | 1048896→4496 | 3→3 | 1048896→4496 | 4/26200/8→4/90/8 |
| large-suffix | 26200→53 | 1048896→3016 | 3→3 | 1048896→3016 | 4/26200/8→4/53/8 |
| large-interior | 26200→95 | 1048896→4696 | 3→3 | 1048896→4696 | 4/26200/8→4/95/8 |
| large-gap | 26200→13264 | 1048672→531232 | 3→3 | 1048672→531232 | 4/26200/4→4/13264/4 |
| large-edge-full-hull | 26200→26200 | 1048672→1048672 | 3→3 | 1048672→1048672 | 4/26200/4→4/26200/4 |
| empty-backed | 26200→26200 | 1048448→1048448 | 2→2 | 1048448→1048448 | 4/26200/0→4/26200/0 |
| zero-one | 768→768 | 31392→31392 | 3→3 | 31392→31392 | 4/768/4→4/768/4 |
| zero-gap | 768→768 | 31392→31392 | 3→3 | 31392→31392 | 4/768/4→4/768/4 |
| zero-prefix24 | 768→727 | 32568→30928 | 3→3 | 32568→30928 | 4/768/25→4/727/25 |
| zero-positive-mix | 768→686 | 31392→28112 | 3→3 | 31392→28112 | 4/768/4→4/686/4 |
| translated | 26200→95 | 1048896→4696 | 3→3 | 1048896→4696 | 4/26200/8→4/95/8 |
| repeated-clipping | 26200→95 | 1048672→4472 | 3→3 | 1048672→4472 | 4/26200/4→4/95/4 |
| empty-unbacked | 0→0 | 448→448 | 1→1 | 448→448 | 4/0/0→4/0/0 |
| mixed-012 | 53168→27063 | 4192952→2096952 | 6→5 | 7337176→3145176 | 4/104800/9→4/52400/9 |
| mixed-021 | 53168→27063 | 4193344→2097344 | 6→5 | 7337792→3145792 | 4/104800/16→4/52400/16 |
| mixed-102 | 53168→27063 | 2158392→2158392 | 6→6 | 3268056→3268056 | 4/53936/9→4/53936/9 |
| mixed-120 | 53168→27063 | 2158392→1083472 | 6→6 | 3268056→1175856 | 4/53936/9→4/27063/9 |
| mixed-201 | 53168→27063 | 4193344→2104944 | 6→6 | 7337792→3160992 | 4/104800/16→4/52590/16 |
| mixed-210 | 53168→27063 | 4193344→1083864 | 6→6 | 7337792→1122632 | 4/104800/16→4/27063/16 |
| mixed-no-positive | 26968→26968 | 2096672→2096672 | 4→4 | 3144672→3144672 | 4/52400/4→4/52400/4 |
| mixed-full-tail | 52416→26311 | 4463008→2374288 | 9→9 | 7743336→3566056 | 4/104816/4820→4/52598/4820 |

## Interpretation and adverse controls

- Large-prefix table 26,200→90 records: 1,044,400 fewer bytes copied per append; cold CPU 83.149→0.314 µs (paired −99.63%, all9 faster than both A), warm79.807→0.193 µs (−99.76%). Peak1,048,896→4,496B, same warm retained capacity. Suffix26,200→53; interior→95; repeated clipping→95; sparse gap→13,264 (internal holes retained). Gap paired −81.58% cold CPU, −80.49% warm; peak1,048,672→531,232B. Local phase gain only.
- Mixed three-path six orders reduce total curve records 53,168→27,063. Cold paired CPU −47.74 to−51.09%, warm−46.38 to−50.25%; one cold mixed-210 block B slower than both (paired max+12.29%, within AA max139.39%); all other mixed cold and all mixed warm blocks B outperform both. Mixed-full-tail cold CPU383.017→200.129 µs (−48.11%), warm177.534→94.383 µs (−46.85%), peak4,463,008→2,374,288B. Capacity sequence-dependent: mixed-102 unchanged despite reduced logical copy, mixed-210 4,193,344→1,083,864B. Do not sum independent cases or claim source memory drop.
- **Directional ordinary concerns:** warm zero-prefix24 CPU0.840→0.892 µs (paired+4.02%), wall0.757→0.819 µs (+5.10%), B slower than both6/9; A/A median6.86%/6.83%, maxima57.61%/63.10%; output capacity32,568→30,928B. Warm empty-unbacked CPU0.00898→0.00973 µs (~0.75ns, paired+9.16%,5/9 slower than both, A/A med/max7.70%/43.50%); wall0.00800→0.00834 µs, paired−0.26%. No memory gain in empty-unbacked. These directional risks are not conclusive regression or evidence of exact no-overhead; preserve controls in native gate.
- Ordinary full/empty/all-zero controls: icon cold CPU+1.94%/wall+2.72%; curved full+3.05/+3.49%; rectangle cold−1.37/−0.81%, warm+3.06/+3.89% (A/A median ~17%). Large-full cold+3.72/+3.69% within A/A med3.84/3.92%; warm+0.96/+1.02%. Full-hull edge, backed empty, zero-only and mixed-no-positive no stable material adverse beyond control variation. Small rectangle mask12→10 records; cold paired CPU−0.18%, wall+2.16%, warm−9.45%/−9.23% amid broad A/A; tiny local savings only. No claim all ordinary unchanged speed, only no confirmed stable material adverse here.

Native HOLD: conditional root locked WgpuHeadlessRenderer offscreen exact RGBA A/B actual PathBuilder positive hull after prior and before trailing nonzero offsets, order reversal and zero controls, actual adapter/backend metadata and nonblank sentinels. No native, WebGL/Wayland, hardware GPU/FPS or whole-app memory claim. No merge/count/acceptance based on this report.
