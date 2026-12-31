# Desktop canonical diff row V2 — HOLD, not counted

Artifact/source proof: source-proof.md, exact cumulative SHA256 `112315bfb6fb5bb9d72c8ae3b9f481550e076e50701d3881c2a568612942c647`, standalone clean SHA `41e29716955cdba19c0f6dd8a22ce3236fd53dcfd00ea2b46ace5a3c8e3f3773`, stable patch-id `eecdb59c5fb93dcc8b9aae058b73b65194229292`. Source peer GO and strict pre/post/apply/reverse checks. Candidate never applied to cumulative or app branch.

- Fixture SHA256 `e9ab0e6947cf091257073940ad5d49645f6b7fed74586ac1e4e189511e6a27a5`.
- System ELF SHA256 `028519b8d74a70e4deb247c00bbb366a69b3d65c56eb76ab1c93e21afda75d45`; Counting ELF `494c542b4ca94def9c3f091111ed9bb67f01eecbdc52deab6c7508d8b3dd6308`.
- Logs: parity `dd5693fdfe15d35f67abef5aa3d37c6bec45c9ad77f53e2c239fbf83810a6bb8`; Counting `35caf6a3386d44f61db774df449b9be4b20810a2097fe5e09e26e69f0cc73ef8`; System `6cda51f436bf39bc5c09b940b2f27d9f73713d2aa77ba60cc3f9dfeedb01c418`.

## Result

Exact 25,493 old/new parser+projection rows passed all field/raw/expanded/width/owner comparisons; Line64→64 B, String/LineText24→24 B. Real Git --no-index patch262,306 B with one 256KiB line legal under 512KiB cap. Rustc1.100.1 -O, CPU5 sole timing slot; 39 phases ×9 same-image A/B/A =351 rows, dedicated Counting executable. Input raw Arc<String> exists before parser/retention measurement. No native/GPU/FPS/PSS or actual repaint frequency measured.

V2 removes V1 upfront tab scan. Real Git256KiB parse wall37.977→35.974→35.605 µs (paired .960, 5/9, AA.168); paint44.982→27.503→39.693 µs (.650,9/9,AA.202); width42.372→28.102→42.946 µs (.615,9/9,AA.137). CPU paired paint.666/width.629, both 9/9. Allocation per visible text preparation 1 alloc262,160 B→0; requested retained parser+presentation bytes525,111→262,967 B (−262,144 B). Extra long-row Arc header +16 B one-time, ordinary counts/slot sizes identical. Tabbed long fallback paint/width allocations exact; retained+16 B only. No-newline width suffix old allocation path exact. This is text prep and allocator requested retention, not whole process.

Strict gate still fails: Unicode64KiB parser wall14.835→30.536→17.137 µs paired1.451 (2/9), CPU13.903→30.499→16.979 ratio1.492 (2/9), AA.359/.335. Ordinary mixed parser wall76.127→76.634→68.826 paired1.201 (2/9), CPU paired1.208 (3/9, AA.104); ordinary mixed width wall1.939→2.456→1.907 paired1.279 (2/9) and CPU paired1.372 (1/9, AA.667). Blank4096 parse wall226.33→287.663→261.523 ratio1.095 (3/9, AA.144). Timing environment noisy, cannot attribute all differences to Arc; however strict ordinary nonregression unproven and some material regressions exceed control noise. HOLD; no more thresholds/tuning, no native verification or publication. V1 HOLD report preserved separately.

## Full time matrix

Per-operation median µs A/B/A2. r = median B/(mean A,A2). Wins count B faster than mean in 9 trials. AA = median absolute A/A2 difference divided by mean. Very short CPU measurements may quantize to zero; not zero actual cost.

| Scenario | Phase | CPU A/B/A2 µs | CPU r,wins,AA | Wall A/B/A2 µs | Wall r,wins,AA |
|---|---|---:|---:|---:|---:|
| tiny | parse_document | 1.0512/1.1188/1.1067 | 1.023, 3/9, 0.155 | 1.0846/1.1225/1.1077 | 0.949, 6/9, 0.229 |
| tiny | paint_text | 0.0567/0.0599/0.0605 | 0.893, 5/9, 0.109 | 0.0575/0.0596/0.0619 | 0.892, 6/9, 0.176 |
| tiny | width_text | 0.0598/0.0663/0.0700 | 1.021, 4/9, 0.158 | 0.0548/0.0642/0.0737 | 1.062, 4/9, 0.207 |
| ordinary-512 | parse_document | 74.6698/72.0006/61.4886 | 1.077, 2/9, 0.248 | 74.4960/70.9386/63.7729 | 1.034, 4/9, 0.187 |
| ordinary-512 | paint_text | 1.3284/1.3339/1.3340 | 1.001, 4/9, 0.015 | 1.1572/1.2895/1.1091 | 1.048, 3/9, 0.138 |
| ordinary-512 | width_text | 1.3301/1.3334/1.3325 | 0.998, 5/9, 0.036 | 1.2501/1.1978/1.1940 | 1.017, 3/9, 0.093 |
| ordinary-mixed | parse_document | 74.6688/74.7016/69.3465 | 1.208, 3/9, 0.104 | 76.1270/76.6344/68.8259 | 1.201, 2/9, 0.240 |
| ordinary-mixed | paint_text | 1.3337/1.4589/2.5516 | 0.760, 6/9, 0.627 | 1.6733/1.7222/1.7151 | 1.050, 4/9, 0.159 |
| ordinary-mixed | width_text | 1.7316/2.6668/1.3339 | 1.372, 1/9, 0.667 | 1.9388/2.4555/1.9073 | 1.279, 2/9, 0.323 |
| blank-4096 | parse_document | 240.0057/293.2131/256.1828 | 1.104, 3/9, 0.133 | 226.3300/287.6628/261.5227 | 1.095, 3/9, 0.144 |
| blank-4096 | paint_text | 0.0000/0.0000/0.0000 | 0.000, 2/9, 2.000 | 0.7936/0.6948/0.6739 | 0.945, 7/9, 0.379 |
| blank-4096 | width_text | 0.0000/0.0000/0.0000 | 0.000, 1/9, 2.000 | 0.7564/0.7129/0.7989 | 0.977, 6/9, 0.146 |
| threshold-4095 | parse_document | 1.5932/2.3635/1.6358 | 1.143, 4/9, 0.286 | 1.4758/2.0541/1.8664 | 0.967, 5/9, 0.162 |
| threshold-4095 | paint_text | 0.7217/0.6401/0.7200 | 0.923, 5/9, 0.408 | 0.6798/0.6324/0.6610 | 1.030, 4/9, 0.406 |
| threshold-4095 | width_text | 0.7200/0.7194/0.6400 | 1.003, 4/9, 0.100 | 0.7043/0.7081/0.6532 | 0.977, 5/9, 0.161 |
| threshold-4096 | parse_document | 2.3485/2.4474/2.8004 | 0.740, 8/9, 0.632 | 2.3961/2.3287/2.9763 | 0.721, 8/9, 0.602 |
| threshold-4096 | paint_text | 1.1199/0.8331/1.2186 | 0.676, 7/9, 0.358 | 1.1412/0.8719/1.1653 | 0.676, 7/9, 0.362 |
| threshold-4096 | width_text | 0.8810/0.6759/0.9803 | 0.737, 8/9, 0.154 | 0.9207/0.9162/1.3844 | 0.744, 7/9, 0.185 |
| unicode-64k | parse_document | 13.9027/30.4993/16.9793 | 1.492, 2/9, 0.335 | 14.8347/30.5359/17.1366 | 1.451, 2/9, 0.359 |
| unicode-64k | paint_text | 14.5747/13.3033/13.3629 | 0.963, 5/9, 0.297 | 13.5262/12.5168/13.9528 | 0.940, 6/9, 0.288 |
| unicode-64k | width_text | 10.6660/8.3334/9.3453 | 0.671, 8/9, 0.140 | 10.6996/8.1583/9.4354 | 0.664, 8/9, 0.149 |
| git-256k | parse_document | 39.0681/31.2552/39.0496 | 0.800, 5/9, 0.150 | 37.9769/35.9739/35.6048 | 0.960, 5/9, 0.168 |
| git-256k | paint_text | 43.1987/28.7432/39.9982 | 0.666, 9/9, 0.154 | 44.9823/27.5032/39.6931 | 0.650, 9/9, 0.202 |
| git-256k | width_text | 43.2752/26.8257/41.9736 | 0.629, 9/9, 0.108 | 42.3721/28.1015/42.9457 | 0.615, 9/9, 0.137 |
| tab-late-256k | parse_document | 39.0839/46.6264/39.1810 | 1.089, 3/9, 0.243 | 39.6659/42.6112/41.0920 | 1.065, 4/9, 0.157 |
| tab-late-256k | paint_text | 97.2069/88.1062/88.0143 | 0.966, 6/9, 0.099 | 102.8544/96.4630/88.3526 | 0.983, 5/9, 0.279 |
| tab-late-256k | width_text | 79.9901/79.0554/77.2361 | 0.908, 5/9, 0.187 | 80.2128/81.9577/75.9668 | 0.903, 5/9, 0.164 |
| tab-early-256k | parse_document | 54.6852/55.2180/48.3010 | 1.103, 4/9, 0.495 | 55.0383/51.7088/46.5491 | 1.026, 4/9, 0.515 |
| tab-early-256k | paint_text | 87.7458/70.6206/79.3615 | 0.997, 6/9, 0.383 | 87.8418/68.6963/78.0915 | 0.998, 5/9, 0.381 |
| tab-early-256k | width_text | 62.0699/60.4959/80.4727 | 0.825, 6/9, 0.377 | 61.5796/61.2504/88.8191 | 0.891, 6/9, 0.314 |
| tab-heavy-64k | parse_document | 10.0071/9.9919/10.0144 | 0.867, 5/9, 0.278 | 10.8600/10.9739/10.7976 | 0.927, 5/9, 0.242 |
| tab-heavy-64k | paint_text | 490.6564/461.1933/496.4184 | 0.935, 6/9, 0.055 | 490.5552/468.5702/504.9237 | 0.913, 5/9, 0.119 |
| tab-heavy-64k | width_text | 599.9779/463.6569/500.4736 | 0.964, 6/9, 0.084 | 601.0087/499.2387/511.6326 | 0.974, 5/9, 0.082 |
| threshold-tabbed | parse_document | 1.1996/1.2003/1.3363 | 0.858, 5/9, 0.213 | 1.2202/1.2112/1.2309 | 0.885, 6/9, 0.131 |
| threshold-tabbed | paint_text | 1.3604/1.2797/1.2802 | 0.971, 5/9, 0.112 | 1.3377/1.2598/1.2157 | 0.960, 5/9, 0.132 |
| threshold-tabbed | width_text | 1.1951/1.3600/1.2008 | 1.061, 4/9, 0.186 | 1.1947/1.3263/1.2143 | 0.925, 5/9, 0.285 |
| newline-256k | parse_document | 31.2506/31.2457/31.4098 | 0.997, 6/9, 0.009 | 33.7151/33.4828/35.5385 | 1.012, 4/9, 0.060 |
| newline-256k | paint_text | 35.2005/26.0981/32.0008 | 0.753, 9/9, 0.148 | 35.4297/26.7851/33.9775 | 0.791, 9/9, 0.131 |
| newline-256k | width_text | 51.2065/50.7470/47.5767 | 1.011, 3/9, 0.173 | 50.3823/50.9483/46.9448 | 1.108, 2/9, 0.155 |

## Full allocation matrix

Requested allocator bytes, calls include alloc/realloc. Retention = allocated minus freed at exact measurement while result still alive. Common input Arc<String> excluded, native font/layout/selection excluded; not PSS.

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
| tab-late-256k | parse_document | 7/263090/263090 | 7/263106/263106 |
| tab-late-256k | paint_text | 3/1048600/1048600 | 3/1048600/1048600 |
| tab-late-256k | width_text | 3/1048600/1048600 | 3/1048600/1048600 |
| tab-late-256k | parse + retained presentation | 11/1311714/786720 (retained 524994) | 11/1311730/786720 (retained 525010) |
| tab-early-256k | parse_document | 7/263090/263090 | 7/263106/263106 |
| tab-early-256k | paint_text | 3/1048600/1048600 | 3/1048600/1048600 |
| tab-early-256k | width_text | 3/1048600/1048600 | 3/1048600/1048600 |
| tab-early-256k | parse + retained presentation | 11/1311714/786720 (retained 524994) | 11/1311730/786720 (retained 525010) |
| tab-heavy-64k | parse_document | 7/66482/66482 | 7/66498/66498 |
| tab-heavy-64k | paint_text | 4/720912/720912 | 4/720912/720912 |
| tab-heavy-64k | width_text | 4/720912/720912 | 4/720912/720912 |
| tab-heavy-64k | parse + retained presentation | 12/787418/459040 (retained 328378) | 12/787434/459040 (retained 328394) |
| threshold-tabbed | parse_document | 7/5042/5042 | 7/5058/5058 |
| threshold-tabbed | paint_text | 3/16408/16408 | 3/16408/16408 |
| threshold-tabbed | width_text | 3/16408/16408 | 3/16408/16408 |
| threshold-tabbed | parse + retained presentation | 11/21474/12576 (retained 8898) | 11/21490/12576 (retained 8914) |
| newline-256k | parse_document | 7/263090/263090 | 7/263106/263106 |
| newline-256k | paint_text | 1/262160/262160 | 0/0/0 |
| newline-256k | width_text | 3/1048632/1048632 | 3/1048632/1048632 |
| newline-256k | parse + retained presentation | 9/525274/288 (retained 524986) | 8/263130/288 (retained 262842) |

All isolated logs/executables retained. BENCH_DONE CPU5 released. No app changes.
