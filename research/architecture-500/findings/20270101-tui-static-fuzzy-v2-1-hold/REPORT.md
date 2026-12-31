# TUI static fuzzy V2.1: hosted phase HOLD (no numbered patch)

Actual run 53055960295, artifact ZIP SHA256 62868b86edb121176a74d1d3feaed85e7378216a3dc0585f077648005c897b56 (494,097 bytes); summary SHA256 5076afdab878e5496cbc5122b0eb2846ab017943e8faa7704cc23b9ee1361954. Independently verified all 176 recorded report files plus summary. Fresh native A clean ce0f built successfully 271.708 s, 223 compiler-artifact events, ELF961fd3a2273281f916b693bd0eb7b01fb152e71cffcd178175faca0543152bff. --list registers 1,086 tests; no test execution/native B. Actual source-linked static phase only; no full application/FPS claim.

Exact candidate9b1fb12ec295b60f0e56144b2be0ac59794d220fd0ed0910bc6a0a140ef7bc8f; V1.2 fixture planb8b2fdb4420ebeb8093712291aeb075dd82eb3a61143b73a5f9c78abcff5df50. Final complete receipt 2739f9a773ca1a9ecf823d12ddae9b366600dcf3d653e10e88b05c8ab26cf034. System/Counting fixture ELF identities 0841bbb7a40155bb44bf60ca1fcde4455097fc607b73474a2f3c2f2f52bf3fba / 381c60b4a3a06d2e415636c408e0ee1b491ab3aff3b0bc2e0034b13aad191662. Raw 681d0d4277ec0b3f44943a16538a6f990c1ff01b7d8ae15fbe462d299e475399; timing 303b1489b699c2a0718a5f039fc331593cea09b4e3cde736446841cc02d0e193; memory c8f867c625c0f1eee5fdcb999a7182f01c8090699f0bd42ae379235b09175f30; memory repeat d02d7f3d3cf2631be8fe58bfd166172861fe0182b5d50cadc276df5be2205b42. All 1,751 process rows raw stdout/stderr byte length/hash/rc/status checked, exact parsed summaries: 52 cases and two complete parity runs, 1,404 timing rows (52×27), 208 primary memory rows, 135 repeat memory rows, 104 Counting rows with valid post-reset peak/monotonic accounting. No result exclusion.

**HOLD.** Strong large search speed and ~12.26 MiB retained PssAnon saving do not offset persistent ordinary lifecycle regressions and duplicate-heavy retained overhead. Lifecycle short total CPU 2.427→3.885 ms per 500 ops (paired +60.5%, B above both A 9/9) and long 246.02→541.06 ms per 4 ops (+121.7%, 9/9). Repeat memory for 50k duplicate-miss and 90%-disabled-miss +1,172 KiB retained PssAnon all 9/9; +1,199,884 bytes requested retained live each. Do not continue native B or count.

Same-run paired analysis per trial compares B to mean(A0,A1), then median percentage; absolute median CPU divided by case repeats (microseconds per operation). A/A noise = median absolute A difference divided by A mean. Last columns primary fresh process requested-live/peak byte delta and retained PssAnon KiB delta, each subtracting each arm baseline; not repeat proof except next table.

| Case | Rows × title bytes | Reps | A CPU µs/op | B CPU µs/op | Paired CPU Δ | Wall Δ | A/A CPU noise | B slower/faster than both | Requested retained Δ B | Requested peak Δ B | PssAnon Δ KiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| static_cold_empty | 0 × 32 | 2000 | 0.326 | 0.341 | +4.71% | +2.72% | 1.91% | 9/0 | +64 | +64 | +0 |
| static_cold_1 | 1 × 32 | 2000 | 0.758 | 0.763 | -0.27% | +0.16% | 0.42% | 3/5 | -92 | -92 | +0 |
| static_cold_4 | 4 × 32 | 1500 | 1.775 | 1.679 | -5.18% | -4.90% | 0.77% | 0/9 | -504 | -660 | +0 |
| static_cold_12 | 12 × 32 | 1000 | 4.634 | 4.158 | -10.04% | -9.67% | 2.04% | 0/9 | -576 | -576 | +0 |
| static_cold_64 | 64 × 32 | 400 | 25.384 | 20.770 | -17.83% | -17.70% | 0.69% | 0/9 | -8784 | -9328 | -8 |
| static_warm_12 | 12 × 32 | 1500 | 1.946 | 1.382 | -29.19% | -26.40% | 0.84% | 0/9 | -576 | -576 | +0 |
| static_noquery_12 | 12 × 32 | 3000 | 0.287 | 0.295 | +3.13% | +1.19% | 2.01% | 7/0 | +64 | +64 | +0 |
| static_noquery_64 | 64 × 32 | 1500 | 0.362 | 0.366 | +0.08% | +0.82% | 1.40% | 3/4 | +64 | +64 | +0 |
| static_long_cold | 64 × 200000 | 4 | 68648.122 | 57301.667 | -16.37% | -16.37% | 1.98% | 0/9 | -12806736 | -12805056 | -12552 |
| static_long_early | 64 × 200000 | 64 | 6042.984 | 7.501 | -99.88% | -99.87% | 0.19% | 0/9 | -12806736 | -12805565 | -12552 |
| static_long_late | 64 × 200000 | 24 | 11446.747 | 5165.364 | -54.83% | -54.82% | 2.00% | 0/9 | -12806736 | -12805565 | -12552 |
| static_long_miss | 64 × 200000 | 64 | 6054.560 | 0.463 | -99.99% | -99.99% | 0.19% | 0/9 | -12806736 | -12803541 | -12552 |
| static_long_multiword | 64 × 200000 | 24 | 38541.291 | 30463.357 | -20.90% | -20.90% | 0.90% | 0/9 | -12806736 | -12805701 | -12552 |
| static_mixed_256 | 256 × 4096 | 24 | 1411.846 | 879.310 | -37.86% | -37.85% | 0.11% | 0/9 | -1059437 | -1050714 | -1016 |
| static_mid_1000 | 1000 × 1000 | 32 | 1043.934 | 427.099 | -59.13% | -59.08% | 0.31% | 0/9 | -1109072 | -1058112 | -1032 |
| static_large_10000 | 10000 × 1000 | 6 | 11200.074 | 4554.405 | -59.01% | -59.01% | 1.14% | 0/9 | -10300624 | -9891264 | -10520 |
| duplicate_1_cold_miss | 1 × 32 | 2000 | 0.542 | 0.544 | +0.46% | +0.46% | 0.92% | 5/1 | -92 | +3 | +0 |
| duplicate_1_warm_miss | 1 × 32 | 2000 | 0.362 | 0.319 | -13.59% | -8.25% | 1.14% | 0/9 | -92 | +3 | +0 |
| duplicate_1000_cold_miss | 1000 × 32 | 100 | 37.213 | 21.806 | -41.29% | -41.07% | 0.31% | 0/9 | +23884 | +23979 | +24 |
| duplicate_1000_warm_miss | 1000 × 32 | 100 | 37.034 | 2.065 | -94.42% | -93.87% | 0.45% | 0/9 | +23884 | +23979 | +24 |
| duplicate_50000_cold_miss | 50000 × 32 | 4 | 1835.288 | 1182.951 | -35.81% | -35.82% | 0.30% | 0/9 | +1199884 | +1199979 | +1172 |
| duplicate_50000_warm_miss | 50000 × 32 | 8 | 1829.903 | 71.695 | -96.06% | -96.04% | 0.24% | 0/9 | +1199884 | +1199979 | +1172 |
| duplicate_1_warm_hit | 1 × 32 | 2000 | 0.528 | 0.481 | -8.80% | -5.61% | 0.92% | 0/9 | -92 | -92 | +0 |
| duplicate_1000_warm_hit | 1000 × 32 | 40 | 120.522 | 79.257 | -34.20% | -34.13% | 0.36% | 0/9 | +23884 | +23884 | +24 |
| duplicate_50000_warm_hit | 50000 × 32 | 3 | 6724.251 | 4552.446 | -32.35% | -32.34% | 0.46% | 0/9 | +1199884 | +1199884 | +1168 |
| duplicate_50000_cold_hit | 50000 × 32 | 3 | 6703.029 | 5793.963 | -13.47% | -13.47% | 0.72% | 0/9 | +1199884 | +1199884 | +1172 |
| disabled90_50000_miss | 50000 × 32 | 8 | 530.897 | 129.456 | -75.60% | -75.59% | 0.94% | 0/9 | +1199884 | +1199979 | +1172 |
| disabled90_50000_hit | 50000 × 32 | 5 | 956.652 | 521.082 | -45.80% | -45.81% | 0.73% | 0/9 | +1199884 | +1199884 | +1172 |
| disabled_all_1000 | 1000 × 32 | 100 | 4.948 | 1.553 | -67.81% | -65.19% | 1.96% | 0/9 | +24064 | +24064 | +24 |
| owned_12_cold | 12 × 32 | 1000 | 4.307 | 4.344 | +0.61% | +0.79% | 1.02% | 5/0 | +0 | +0 | +0 |
| owned_12_warm | 12 × 32 | 1500 | 1.402 | 1.418 | +1.26% | +1.30% | 1.09% | 6/1 | +0 | +0 | +0 |
| owned_12_replace | 12 × 32 | 1000 | 4.632 | 4.683 | +0.96% | +0.92% | 1.19% | 6/1 | +0 | +0 | +0 |
| owned_128_mixed | 128 × 128 | 200 | 56.964 | 57.105 | +0.30% | +0.27% | 0.30% | 5/1 | +0 | +0 | +0 |
| dynamic_12_fresh_cold | 12 × 32 | 1000 | 4.365 | 4.408 | +0.61% | +0.80% | 1.12% | 5/1 | +0 | +0 | +0 |
| dynamic_12_fresh_warm | 12 × 32 | 1500 | 1.464 | 1.473 | +0.68% | +0.54% | 1.24% | 4/0 | +0 | +0 | +0 |
| dynamic_128_fresh | 128 × 128 | 200 | 56.794 | 56.851 | +0.15% | +0.11% | 0.19% | 5/2 | +0 | +0 | +0 |
| dynamic_128_shared | 128 × 128 | 200 | 19.663 | 19.886 | +0.62% | +0.73% | 0.61% | 6/1 | +0 | +0 | +0 |
| dynamic_12_shared | 12 × 32 | 1500 | 1.294 | 1.306 | +1.27% | +1.64% | 1.05% | 6/0 | +0 | +0 | +0 |
| static_lifecycle_short | 12 × 32 | 500 | 4.853 | 7.769 | +60.49% | +57.80% | 1.09% | 9/0 | +64 | -56 | +4 |
| static_lifecycle_long | 64 × 200000 | 4 | 61504.556 | 135265.217 | +121.67% | +121.67% | 9.48% | 9/0 | +64 | -440 | -288 |
| static_full_noquery_12 | 12 × 32 | 4000 | 0.176 | 0.183 | +4.28% | +4.20% | 3.37% | 9/0 | +64 | +64 | +0 |
| static_full_search_1 | 1 × 32 | 4000 | 0.841 | 0.815 | -3.20% | -3.02% | 1.43% | 0/8 | -92 | -92 | +0 |
| static_full_search_12 | 12 × 32 | 4000 | 6.280 | 5.265 | -15.98% | -15.99% | 0.93% | 0/9 | -576 | -576 | +0 |
| owned_full_search_12 | 12 × 32 | 3000 | 6.236 | 6.373 | +2.43% | +2.43% | 0.36% | 8/0 | +0 | +0 | +0 |
| dynamic_fresh_full_search_12 | 12 × 32 | 3000 | 6.514 | 6.558 | +0.26% | +0.23% | 1.03% | 4/1 | +0 | +0 | +0 |
| dynamic_shared_full_search_12 | 12 × 32 | 3000 | 5.122 | 5.185 | +1.69% | +1.69% | 0.72% | 8/0 | +0 | +0 | +0 |
| static_batch_warm_12 | 12 × 32 | 4000 | 1.678 | 1.147 | -31.68% | -31.56% | 0.36% | 0/9 | -576 | -576 | +0 |
| owned_batch_warm_12 | 12 × 32 | 4000 | 1.139 | 1.136 | -0.35% | -0.39% | 1.15% | 2/1 | +0 | +0 | +0 |
| dynamic_fresh_batch_warm_12 | 12 × 32 | 4000 | 1.177 | 1.174 | -0.33% | -0.42% | 0.48% | 3/2 | +0 | +0 | +0 |
| dynamic_shared_batch_warm_12 | 12 × 32 | 4000 | 1.069 | 1.075 | +0.40% | +0.32% | 0.59% | 6/0 | +0 | +0 | +0 |
| dynamic_12_fresh_life | 12 × 32 | 1000 | 4.794 | 4.815 | +0.84% | +0.67% | 0.91% | 6/1 | +0 | +0 | +0 |
| dynamic_12_shared_life | 12 × 32 | 1000 | 3.822 | 3.852 | +0.59% | +0.53% | 1.47% | 4/0 | +0 | +0 | +0 |

Repeated System memory retained PssAnon KiB vs per-arm baseline, B minus mean(A0,A1) per balanced trial:

| Case | Median delta | Range | positive of 9 |
|---|---:|---:|---:|
| static_long_cold | -12552.0 | -12552.0…-12552.0 | 0/9 |
| static_long_early | -12552.0 | -12552.0…-12552.0 | 0/9 |
| static_noquery_12 | +0.0 | +0.0…+0.0 | 0/9 |
| duplicate_50000_warm_miss | +1172.0 | +1172.0…+1172.0 | 9/9 |
| disabled90_50000_miss | +1172.0 | +1172.0…+1172.0 | 9/9 |

System VmHWM is a kernel approximate RSS stat, not an exact measured PssAnon peak. 91 downward VmHWM transitions in 239 System observations, minimum −164 KiB; all observations retained. Counting requested heap invariant valid. Linux manual explicitly notes VmHWM inaccuracy: https://www.man7.org/linux/man-pages/man5/proc_pid_status.5.html; kernel RSS asynchronously accounted: https://docs.kernel.org/filesystems/proc.html.

Other V1.2 phases: Draft and Markdown System/Counting binaries built and parity passed, then both guard failed on incorrect monotonic assumption on actual System VmHWM. Draft raw158 rows SHA cf9097a4fce1c5608e076ee3cf62fb0a79b7ee287b19c0a55222fbe6895969ba; last old single_cold_2m system [PssAnon,VmHWM] baseline[2872,7020], retained[5612,7824], release[2880,7716]. Markdown raw695 rows SHA4bbca0971580b0f3314cfe1c143bcd4e31f3bcf4ec0958c1da6454c69b4b9c84; last old plain_10000_00 baseline[1416,3772], retained[17288,19704], release[16584,19696]. Child rc0; guard assertion failure. These are incomplete phase observations, not acceptance or complete timing. V1.3 must retain exact raw samples and Counting checks; record observed max/downward transitions, fresh matched native A, no re-running static for this candidate.
