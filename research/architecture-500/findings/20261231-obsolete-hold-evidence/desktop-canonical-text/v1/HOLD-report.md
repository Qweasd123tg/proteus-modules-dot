# Desktop canonical diff row V1 — HOLD, not counted

Exact base Desktop `640c101dd84a7333fa5d7c69e92f236d7501d243` cumulative independent accepted patches. The source-only candidate never touched cumulative or an app branch.

- Cumulative patch SHA256 `a94a66440e6c2ee9e309ac7f4c8b396c1a397784fe29ddbbcf9c1bd7a811f666`.
- Standalone exact clean HEAD patch SHA256 `eb815f40d699a9106563ef46be32c7f0bae2738eebd757cb7634d83c9afd144f`.
- Stable patch-id `28611097a428352537672d2e090ffd371ac38c5a`.
- Fixture SHA256 `615122480553ca83637c505accf521b6bf0914d07d963a5770929092665fb7d3`.
- System ELF SHA256 `6b130d00f051063bc886a46aec59b9eb4cbfd4e7af6f8b02d7cf0732aaef1497`; Counting ELF `88d3262ce10a71b94ee24feec3db442d460294dd4274281bfe1ac858900aaf7b`.
- Logs: parity `dd5693fdfe15d35f67abef5aa3d37c6bec45c9ad77f53e2c239fbf83810a6bb8`; counting `f1f2f0c6b9bf69e481b5baebcf462a3b76d50c64d9f55dd1bbe0d33f6b45e14d`; System `ce8b1351fc0ce69792ba08b80c40cb00b36b12383677343b068cc1193af114c6`.

## Result and why HOLD

The exact old/new unpublished proteus-diff parser and pinned GPUI SharedString 0.3.0/SmolStr 0.3.6 projection matched 25,493 exact row outputs, including source bytes, parsed offsets, line kinds, metadata, clipboard raw blocks, expanded text, width source, no-newline suffix, and owner identity. Line size remained 64 B, string representation 24 B. System was rustc 1.100.1 -O, CPU5, 33 stages ×9 same-image A/B/A trials (297 total). Allocation counts use separate Counting executable, not System time. Actual Git --no-index fixture262,306 B contains a 256 KiB source line below Core cap512KiB. Input Arc<String> already exists at start of parser/retention phase; no network, native font, GPUI frame timing or actual application repaint frequency was measured.

Canonical owner eliminates the paint/width text preparation allocation on eligible long lines. In the legal Git256KiB case paint time 77.0735→0.0365→54.3827 µs, width60.1715→0.0511→66.7607 µs, each 9/9 wins. Counting 1 allocation/262,160 B→0 per text preparation. Retained parser+one presentation requested bytes 525,111→262,967 B (−262,144 B); parser-only +16 B Arc header. This is allocator requested bytes at that exact phase, not process PSS. Candidate had exact ordinary allocation/retention counts.

However, V1 classifies tab-free during parse with a new full byte scan on long lines. The actual parser freshly owns the row anyway; this scan is redundant before a visible paint and causes material regressions: Unicode64KiB parser wall 10.3405→20.4456→10.5891 µs, paired B/(mean A,A2)=1.846 (1/9 wins); legal Git256KiB 52.6102→68.6049→48.9008 µs, ratio1.426 (0/9); late-tab256KiB 59.9247→104.8913→54.5950 µs, ratio2.079 (2/9); no-newline256KiB42.7005→72.7728→41.1978 µs, ratio1.721 (0/9). A/A spread cannot explain these repeats. Ordinary and tab-early controls noisy. The redundant tab test is the source-linked hypothesis for the regression; no isolated attribution beyond that source and measurements. HOLD even though warm projection gains are large; do not publish/count. V2 structurally removes this extra parser scan and keeps existing render-side tab test, remeasure.

## Full time matrix

Each cell is median per-operation µs A/B/A2; ratio = median B/(mean(A,A2)); wins = B faster than the mean in 9 pairs; AA = median absolute A/A2 difference divided by their mean, in fraction. CPU schedstat coarse ticks can yield zero for very short B or blank batches; this is not zero actual CPU. Wall confirms timings. High A/A noise means ordinary borderline results cannot establish no regression.

| Scenario | Phase | CPU A/B/A2 µs | CPU ratio, wins, AA | Wall A/B/A2 µs | Wall ratio, wins, AA |
|---|---|---:|---:|---:|---:|
| tiny | parse_document | 1.2566/1.6486/1.7394 | 0.912, 7/9, 0.475 | 1.4153/1.7194/1.7389 | 0.909, 6/9, 0.419 |
| tiny | paint_text | 0.1497/0.1233/0.1375 | 0.891, 8/9, 0.583 | 0.1492/0.1258/0.1320 | 0.530, 8/9, 0.580 |
| tiny | width_text | 0.0900/0.0700/0.0991 | 0.812, 5/9, 0.222 | 0.0898/0.0664/0.1039 | 0.668, 5/9, 0.195 |
| ordinary-512 | parse_document | 89.1574/95.2831/90.9651 | 1.004, 4/9, 0.212 | 91.7465/95.8159/91.7204 | 1.006, 4/9, 0.238 |
| ordinary-512 | paint_text | 1.3567/1.3344/1.3339 | 0.967, 5/9, 0.077 | 1.4049/1.6119/1.3580 | 1.193, 2/9, 0.118 |
| ordinary-512 | width_text | 1.6394/1.3343/1.6480 | 0.908, 7/9, 0.535 | 1.8886/1.5491/1.8755 | 0.937, 7/9, 0.215 |
| ordinary-mixed | parse_document | 89.8311/72.2940/70.0007 | 1.027, 4/9, 0.322 | 88.7827/71.8984/70.5044 | 1.018, 4/9, 0.234 |
| ordinary-mixed | paint_text | 1.7425/1.3992/2.6019 | 0.718, 7/9, 0.562 | 2.4099/1.8066/1.7966 | 0.742, 6/9, 0.413 |
| ordinary-mixed | width_text | 1.3340/2.6155/1.3331 | 1.003, 4/9, 0.366 | 1.6036/1.7048/2.0151 | 0.973, 5/9, 0.156 |
| blank-4096 | parse_document | 239.9883/276.8111/266.4791 | 1.091, 4/9, 0.227 | 243.9685/272.9873/256.6289 | 1.100, 4/9, 0.260 |
| blank-4096 | paint_text | 0.0000/0.0000/0.0000 | 0.000, 2/9, 1.657 | 0.9000/0.8147/1.0885 | 0.817, 5/9, 0.460 |
| blank-4096 | width_text | 0.0000/0.0000/0.0000 | 0.000, 2/9, 2.000 | 0.9910/1.0484/1.3294 | 0.942, 6/9, 0.261 |
| threshold-4095 | parse_document | 2.0084/2.3054/1.9998 | 1.026, 3/9, 0.320 | 2.1546/2.4728/1.9395 | 0.999, 5/9, 0.312 |
| threshold-4095 | paint_text | 0.6170/0.6397/0.6399 | 0.960, 5/9, 0.149 | 0.5953/0.6483/0.6541 | 1.032, 3/9, 0.098 |
| threshold-4095 | width_text | 0.7202/0.6210/0.7110 | 0.833, 8/9, 0.090 | 0.7149/0.5998/0.7296 | 0.837, 8/9, 0.152 |
| threshold-4096 | parse_document | 1.6005/2.4359/2.0462 | 1.297, 2/9, 0.522 | 1.6812/2.4276/1.8427 | 1.292, 2/9, 0.229 |
| threshold-4096 | paint_text | 0.7203/0.0000/0.6398 | 0.000, 9/9, 0.286 | 0.6971/0.0079/0.6049 | 0.014, 9/9, 0.185 |
| threshold-4096 | width_text | 0.6470/0.0000/0.7342 | 0.000, 9/9, 0.212 | 0.5965/0.0094/0.6673 | 0.017, 9/9, 0.135 |
| unicode-64k | parse_document | 10.0083/20.1245/9.9994 | 1.730, 0/9, 0.276 | 10.3405/20.4456/10.5891 | 1.846, 1/9, 0.145 |
| unicode-64k | paint_text | 10.7698/0.0000/13.3344 | 0.000, 9/9, 0.256 | 10.6941/0.0075/13.7194 | 0.001, 9/9, 0.229 |
| unicode-64k | width_text | 13.3311/0.0000/12.0010 | 0.000, 9/9, 0.402 | 12.6499/0.0091/11.9232 | 0.001, 9/9, 0.344 |
| git-256k | parse_document | 52.9530/70.5362/46.5503 | 1.555, 1/9, 0.328 | 52.6102/68.6049/48.9008 | 1.426, 0/9, 0.319 |
| git-256k | paint_text | 76.7985/0.0000/54.6924 | 0.000, 9/9, 0.232 | 77.0735/0.0365/54.3827 | 0.001, 9/9, 0.240 |
| git-256k | width_text | 61.0045/0.0000/67.3796 | 0.000, 9/9, 0.292 | 60.1715/0.0511/66.7607 | 0.001, 9/9, 0.306 |
| tab-late-256k | parse_document | 62.8376/107.7466/54.6410 | 1.690, 2/9, 0.301 | 59.9247/104.8913/54.5950 | 2.079, 2/9, 0.309 |
| tab-late-256k | paint_text | 95.9948/122.6687/109.4582 | 1.065, 4/9, 0.345 | 97.7077/122.9482/109.1316 | 1.056, 4/9, 0.312 |
| tab-late-256k | width_text | 93.4058/101.3322/95.3011 | 1.135, 2/9, 0.402 | 92.4263/101.1513/104.7832 | 1.124, 2/9, 0.395 |
| tab-early-256k | parse_document | 54.2054/54.6925/70.7464 | 0.948, 6/9, 0.174 | 55.3760/59.6411/70.1577 | 0.947, 5/9, 0.157 |
| tab-early-256k | paint_text | 50.6575/64.1408/64.0256 | 0.944, 5/9, 0.285 | 50.6502/63.5086/63.9672 | 0.933, 5/9, 0.310 |
| tab-early-256k | width_text | 69.2912/53.3200/58.3362 | 0.802, 6/9, 0.171 | 69.0202/52.0326/63.2840 | 0.801, 6/9, 0.123 |
| newline-256k | parse_document | 43.2502/70.0320/46.5856 | 1.584, 0/9, 0.223 | 42.7005/72.7728/41.1978 | 1.721, 0/9, 0.112 |
| newline-256k | paint_text | 41.6001/0.0000/46.3739 | 0.000, 9/9, 0.425 | 41.2393/0.0073/45.8303 | 0.000, 9/9, 0.445 |
| newline-256k | width_text | 54.7402/59.1925/62.4007 | 0.994, 5/9, 0.217 | 53.8076/58.8571/62.0607 | 1.003, 4/9, 0.235 |

## Full allocation matrix

Requested allocator bytes, calls include alloc/realloc, separately linked counting allocator; retained bytes = allocations minus frees at the exact retained phase. Both old and new input Arc<String> already owned outside the phase. This is not PSS. No accounting for all GPUI glyphs, layout cache or selection fallback String.

| Scenario | Phase | Old calls/bytes/free | New calls/bytes/free |
|---|---|---:|---:|
| tiny | parse_document | 7/951/951 | 7/951/951 |
| tiny | paint_text | 0/0/0 | 0/0/0 |
| tiny | width_text | 0/0/0 | 0/0/0 |
| tiny | parse + retained presentation | 8/975/288 (retained 687) | 8/975/288 (retained 687) |
| ordinary-512 | parse_document | 524/74434/74434 | 524/74434/74434 |
| ordinary-512 | paint_text | 0/0/0 | 0/0/0 |
| ordinary-512 | width_text | 0/0/0 | 0/0/0 |
| ordinary-512 | parse + retained presentation | 525/86722/32544 (retained 54178) | 525/86722/32544 (retained 54178) |
| ordinary-mixed | parse_document | 396/70844/70844 | 396/70844/70844 |
| ordinary-mixed | paint_text | 16/264/264 | 16/264/264 |
| ordinary-mixed | width_text | 16/264/264 | 16/264/264 |
| ordinary-mixed | parse + retained presentation | 653/87356/36768 (retained 50588) | 653/87356/36768 (retained 50588) |
| blank-4096 | parse_document | 15/524658/524658 | 15/524658/524658 |
| blank-4096 | paint_text | 0/0/0 | 0/0/0 |
| blank-4096 | width_text | 0/0/0 | 0/0/0 |
| blank-4096 | parse + retained presentation | 16/622962/261920 (retained 361042) | 16/622962/261920 (retained 361042) |
| threshold-4095 | parse_document | 7/5041/5041 | 7/5041/5041 |
| threshold-4095 | paint_text | 1/4112/4112 | 1/4112/4112 |
| threshold-4095 | width_text | 1/4112/4112 | 1/4112/4112 |
| threshold-4095 | parse + retained presentation | 9/9177/288 (retained 8889) | 9/9177/288 (retained 8889) |
| threshold-4096 | parse_document | 7/5042/5042 | 7/5058/5058 |
| threshold-4096 | paint_text | 1/4112/4112 | 0/0/0 |
| threshold-4096 | width_text | 1/4112/4112 | 0/0/0 |
| threshold-4096 | parse + retained presentation | 9/9178/288 (retained 8890) | 8/5082/288 (retained 4794) |
| unicode-64k | parse_document | 7/66482/66482 | 7/66498/66498 |
| unicode-64k | paint_text | 1/65552/65552 | 0/0/0 |
| unicode-64k | width_text | 1/65552/65552 | 0/0/0 |
| unicode-64k | parse + retained presentation | 9/132058/288 (retained 131770) | 8/66522/288 (retained 66234) |
| git-256k | parse_document | 9/263191/263191 | 9/263207/263207 |
| git-256k | paint_text | 1/262160/262160 | 0/0/0 |
| git-256k | width_text | 1/262160/262160 | 0/0/0 |
| git-256k | parse + retained presentation | 11/525399/288 (retained 525111) | 10/263255/288 (retained 262967) |
| tab-late-256k | parse_document | 7/263090/263090 | 7/263090/263090 |
| tab-late-256k | paint_text | 3/1048600/1048600 | 3/1048600/1048600 |
| tab-late-256k | width_text | 3/1048600/1048600 | 3/1048600/1048600 |
| tab-late-256k | parse + retained presentation | 11/1311714/786720 (retained 524994) | 11/1311714/786720 (retained 524994) |
| tab-early-256k | parse_document | 7/263090/263090 | 7/263090/263090 |
| tab-early-256k | paint_text | 3/1048600/1048600 | 3/1048600/1048600 |
| tab-early-256k | width_text | 3/1048600/1048600 | 3/1048600/1048600 |
| tab-early-256k | parse + retained presentation | 11/1311714/786720 (retained 524994) | 11/1311714/786720 (retained 524994) |
| newline-256k | parse_document | 7/263090/263090 | 7/263106/263106 |
| newline-256k | paint_text | 1/262160/262160 | 0/0/0 |
| newline-256k | width_text | 3/1048632/1048632 | 3/1048632/1048632 |
| newline-256k | parse + retained presentation | 9/525274/288 (retained 524986) | 8/263130/288 (retained 262842) |

No native Cargo test, no product patch application, no publication. CPU5 lease released after exact timing.
