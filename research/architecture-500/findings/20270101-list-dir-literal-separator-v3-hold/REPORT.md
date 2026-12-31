# HOLD — list_dir fused ASCII witness and separator ownership V3

**Disposition:** do not accept or count. The combined source-linked renderer + encoder phase shows substantial ASCII gains and fixes V2's persistent all-Unicode penalty, but a legal early-escape fallback remains materially slower in two independent same-ELF series. Native semantic gate not run or claimed. No V4 proposed for counting.

## Exact source and scope

- Modules base `1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c`, tree `2141edae93860a0155eb12c0e8adfbf7209d735f`; Core contract pin `6b35ec528b44cf42c3fcd17206ced1f26d0efea5`, Rust 1.100.1, exact lock `00961c0075fdbba68eeced88b8c5f331fa6dbc2fe37cff1677bde4bb2df25640`.
- Sole product path `tool/file-tools/src/list.rs`, Git pre `8eb0e8a0777033b197e311ef63b53dcb22b264f1` → post `763c8530c0cb3077d5372a013bbb281284107bd6`, SHA256 pre `228121aa543b9a971d87b481dcb3202ec20718ff6b6b50a1481e6f32558d0f71` → post `39314340580ee3fa1a2aa5975aab4032cb8df09035b8c6ee1f4da06b98756f5e`.
- Standalone source candidate SHA256 `c5bcf9168055683785d8ea0222d5d9eef74188a67ab4e688e08bc229bcd5e272` (20336 bytes), patch-id `5d5fad223fad35b1df79bb9fde7cb8b4439f28c0`; independent strict forward/reverse source check and source peer passed. No rejected V1/V2 prerequisite; no contract/pin or other module changes.
- Fixture SHA256 `6232f3c1ec0286a8ce3d75b5be3634c831d050ad35ac4fe64510662779e40710` (27494 bytes). Actual contiguous before renderer+encoder source SHA `de24276f804d52926c02b74486853ac029a11deb9b3f2bd26bb040e373397b43` and after `240648a39e44ba55422963832b57c45fc394c32692f52572d213a35f41fe954d`, verified against exact source. Phase manifest SHA `3bdecc4acddb9b6d6b93143f1a96aa82ea3263c3a4d88a9afad1658b4abb0ac7`, guard SHA `5739ac926f9e2fe2b7bdc4669c18efff17130f14896bb83eafadce16b9890940`.
- Same actual sorted owned rows enter A/B; clock includes exact body budgeting, row retirement, rendering, metadata construction, serialization, reply drop. No directory enumeration/sort/process/Core/UI/FPS/RSS/PSS or end-to-end tool timing. Separate System timing and Counting diagnostics. Input clones are prepared outside clocks with ~32 MiB requested-storage cap. 26 scenarios, two full same-ELF suites, 160 process receipts, 1404 System timing rows (18 A1/A2/B triples per scenario),104 Counting records. Full parity both ELFs in both suites; five Stop checkpoint positions (1,2,8,16,31), raw output matches stock SDK and exact returned/encoded counts, literal certificate and threshold predictions validated. Both source-linked suites succeeded; not native integration.

V3 uses a fused byte reduction to certify literal ASCII names and count them as their byte length while the retained prefix remains literal. On first exceptional row and later rows, original exact JSON body counter is used, preserving row/cancel/cap/footer admission. Certified omitted Unicode/escaped rows may roll back to a valid ASCII prefix. Encoder retains the V2 safe backward separator span donation only for certified output ≥128 KiB and exact separator expansion/unique SDK slot. Unicode, escape-heavy, ambiguous and small paths use original encoder. Wire and caps unchanged.

## Results

Combined baseline/replacement values below are pooled A1/A2 and B sample medians in microseconds. Percentage is median of per-triple B / ((A1+A2)/2) − 1; A/A is median symmetric within-triple spread |A1−A2| / ((A1+A2)/2). Thus absolute medians need not have the same ratio as paired delta. Lower time better. A win is B below paired A average.

| Case | A CPU µs | B CPU µs | Primary paired CPU | Repeat paired CPU | Combined CPU | Wins | Combined wall | CPU A/A |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| empty | 4.23 | 3.69 | -0.02% | -5.16% | -3.37% | 12/18 | -3.38% | 15.89% |
| empty-footer | 5.26 | 5.67 | +4.65% | -5.82% | -1.20% | 9/18 | -1.20% | 11.27% |
| one-short | 3.19 | 3.06 | -4.24% | -1.80% | -4.04% | 11/18 | -4.07% | 7.23% |
| ten-short | 6.32 | 5.53 | -10.96% | -8.56% | -9.76% | 15/18 | -9.77% | 6.44% |
| ten-unicode | 7.82 | 7.83 | -6.85% | +12.39% | -2.60% | 10/18 | -4.49% | 11.58% |
| ten-escaped | 15.15 | 14.28 | +0.57% | -5.29% | -0.12% | 9/18 | -0.13% | 4.36% |
| ordinary200 | 59.14 | 56.16 | +15.85% | -8.38% | -7.15% | 11/18 | -7.79% | 14.91% |
| medium512 | 140.50 | 112.90 | -10.91% | -13.36% | -12.02% | 15/18 | -12.41% | 15.80% |
| mid1024 | 249.62 | 112.75 | -55.78% | -54.95% | -55.01% | 18/18 | -55.02% | 9.58% |
| wide4096-short | 615.15 | 375.02 | -44.67% | -36.82% | -38.93% | 18/18 | -38.92% | 9.99% |
| wide4096-long | 1902.74 | 797.82 | -61.96% | -55.77% | -60.77% | 18/18 | -60.78% | 17.37% |
| wide4097-footer | 2178.82 | 1073.04 | -55.08% | -51.88% | -53.62% | 18/18 | -53.63% | 13.35% |
| wide-dense-escapes | 10730.35 | 9396.62 | -16.88% | -0.07% | -4.14% | 12/18 | -4.31% | 13.93% |
| wide-unicode-first | 491.29 | 520.24 | +11.63% | -0.19% | +2.57% | 9/18 | +2.46% | 12.27% |
| wide-unicode-last | 497.82 | 420.02 | -23.22% | -16.39% | -17.35% | 16/18 | -17.37% | 7.10% |
| wide-unicode-long | 3400.49 | 3261.36 | -4.41% | -1.45% | -1.96% | 11/18 | -1.94% | 14.81% |
| wide-unicode-footer | 3355.23 | 3133.11 | -9.86% | -8.82% | -9.34% | 11/18 | -9.34% | 8.61% |
| wide-escape-first | 3504.86 | 3703.35 | +10.64% | +14.45% | +11.16% | 6/18 | +11.15% | 6.91% |
| wide-escape-last | 3597.18 | 2857.53 | -22.86% | -30.47% | -27.20% | 16/18 | -27.62% | 18.50% |
| boundary-128k-minus | 400.92 | 357.89 | -9.51% | -15.30% | -13.39% | 15/18 | -13.39% | 9.97% |
| boundary-128k-exact | 302.48 | 140.75 | -45.08% | -47.79% | -46.85% | 18/18 | -46.86% | 10.68% |
| boundary-128k-plus | 326.80 | 144.86 | -48.06% | -57.96% | -52.32% | 18/18 | -52.33% | 13.21% |
| ambiguous-slot | 255.67 | 232.14 | -9.77% | -16.19% | -10.98% | 13/18 | -10.98% | 13.74% |
| rollback-unicode-footer | 1682.29 | 701.86 | -59.67% | -61.38% | -60.53% | 17/18 | -60.54% | 13.21% |
| rollback-escape-cap | 1730.12 | 775.07 | -57.33% | -59.67% | -58.50% | 18/18 | -58.49% | 13.39% |
| full-budget-unicode | 2746.30 | 1819.44 | -26.54% | -33.83% | -31.33% | 18/18 | -31.34% | 19.06% |

**Target:** wide4096-long ASCII pooled CPU 1902.74→797.82 µs, paired -60.77%,18/18 wins; footer -53.62%; mid1024 -55.01%. The all-long UTF-8 path is now -1.96% (not the previous V2 +60% regression); Unicode footer -9.34%. Cap/footer rollback tests retain 4095 rows with exactly 1,048,415 encoded output bytes and certified ASCII; full-budget retained Unicode exactly 1,048,576 bytes remains fallback. Ordinary200's initial adverse sample did not repeat and combined paired CPU improved -7.15%.

**Blocking legal fallback:** wide-escape-first (4096 distinct 240-byte names, first sorted filename contains a legal quote, rest plain) emits exact 1,015,809-byte encoded output; new direct encoder is not used. Primary +10.6400% CPU,3/9 wins, repeat +14.4518%,3/9, combined +11.1590% CPU/+11.1532% wall,6/18 wins, and symmetric CPU A/A 6.91%. Median paired absolute CPU penalty +444.35 µs. This is repeatable material regression in a legal fallback despite target gains. Do not average it away.

**Requested allocations:** exact identical A/B in all 26 cases, both runs, including calls, cumulative requested bytes, peak live, live at return and after drop. Combined renderer's input/temporary output lifetime dominates, so V2's encoder-only requested-peak saving is not a combined-phase RAM cut. Wide ASCII long 28 calls,2,026,470 bytes requested,extra peak1,007,615 bytes; footer32/2,026,750/1,007,709; rollback32/2,091,776/1,039,975; Unicode long same as ASCII. No RSS/PSS or memory improvement claim.

## Cause and follow-up boundary

Source-level ordinary fallback executes a per-row literal-prefix condition even after the first exceptional row permanently invalidates the current proof. Read-only compiled output from exact System ELF showed after renderer body size 0xd40 vs before0xadb; comparison at 0x9c4c8 branches to stock count after exception. Both compiled scalar byte-count inner loops use equivalent six-instruction escape-table scan sequences (after 0x9c690–0x9c6a5; before 0xa5f00–0xa5f15), while after outer loop has modified state, spills and index test. 4095 extra simple comparisons alone are not a proven cause of +444 µs; no isolated counter/timing established attribution. Do not claim a machine-code root cause. A two-phase iterator handoff could avoid the repeated certificate condition after the first exceptional row, but would need separate source/native/phase validation and is not pursued here.

## Exact evidence and clean restoration

System ELF `8c3b80a633c59fc51ee9be132f9235b8423b76bc7e232a8a570cf84ebfddfdb6` (2,107,296 bytes), build receipt `b6d68a3a3882b56a5f7f07cc2aef4806c6392001a6e0f38062c68c204f4cbee4` (179,626 B), complete `b00116bea5ca47e83018511c1dc12c1ded5701e9816c9d02890b87d5d119accb`.
Counting ELF `bcb6c80308f1989b3e932eca94eecc327594918ccdacc652b6580ee7be79c0e5` (2,109,432 B), build receipt `5a43f98e3b709810eb425d2cb40d5f796df2b1b9976002dc9f17f050010b6a15` (179,649 B), complete `e9f629d0189e7ab3913b59f299ad4ff7dd9c167f47bc2fae3042134b2fa60797`. Both actual Cargo exit0, new non-test opt3 artifacts, exact same four dependency artifact records. Source restored receipt SHA `c4bf6ac9318f5f7ba16aaeadb1ddfb4315960ccf655578366d7ac23c581faf74` (1223 B), actual clean base tree and preimage verified, no untracked fixture. No native build, no patch acceptance.

| Run | Complete SHA256 | Original raw SHA256 (bytes) | Timing JSON SHA256 (bytes) |
|---|---|---|---|
| bench | `6f7364d238cb3086fd94115b5d0300faffe87c070e4b1f61b956486e336baaea` | `8972f37328d1dd005af5b8918f6e702442b165f8b2776b2be9741bac701ff7f3` (155293) | `95685c666a24736b97da003f667facff6010fa763c8565c27b33a3d48a02c5e0` (115063) |
| bench-repeat | `ecf3aa7b51c68a75e682c80161f8446153d8a4377bc60ffd336214fa3b4b0090` | `6859e12922e4f60e44c9974286a97404f24b3de6ed98a1349e2049d476f6ce28` (155223) | `6d63a595d7528e142deac5e9070e61c3699d33b9d6b8f273a65197c49f0b66ba` (115025) |

Public-safe raw derivative preserves every child stdout/stderr text byte and original hashes, command mode/args, exit, elapsed and sampled resource fields; omits original absolute executable argv and host start timestamp. Each four-part series covers all 80 sequential receipts. Original raw digest above, not relabeled as derivative digest.

| Derivative | Sequence | Bytes | SHA256 |
|---|---|---:|---|
| raw-primary-part1.json | 1–20 | 32477 | `f249b3ce22adee7e720267b3ce3f6de222822ec7c49168e6d651a476d9c54340` |
| raw-primary-part2.json | 21–40 | 29520 | `2710af5adf30583fed2bb4091e547668492f03ce6f9906da08d65e99ada9ea7a` |
| raw-primary-part3.json | 41–60 | 30824 | `782055832afc23c9e0d631b0d42ca81d32ede702f40c3a4357e8529c7be2bb20` |
| raw-primary-part4.json | 61–80 | 28878 | `dc0c9c92ff25285066056962cdbc32dc7556bf7bbaa2e52e1aabbc4eb71b74b1` |
| raw-repeat-part1.json | 1–20 | 32494 | `a24a6bc8612b0745fdd46e9a26b44593a4215123c0569db4e36371795cdbbe64` |
| raw-repeat-part2.json | 21–40 | 29490 | `b397ac827a94d7474b63d8993d0131aad2d6e69eb3c4edd6977f80a8df0cfea5` |
| raw-repeat-part3.json | 41–60 | 30822 | `74fb7328f4a6e3e9a8b7406ac0dd5ef1cbf15d983f20ee9a90016df689735fcf` |
| raw-repeat-part4.json | 61–80 | 28870 | `1556b37e38325c79988a5d48930e07d01cd1cea2d5bf4389c83970500e78702d` |


The public evidence shipped here uses a separate decoded derivative (private argv omitted; original and decoded hashes in public-derivative-manifest.json). Timing and completion JSON are exact originals.
