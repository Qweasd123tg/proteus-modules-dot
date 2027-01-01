# Android code lexer bulk scanning V1 — measured HOLD

Baseline Android `88ef9e5c821683d6d625e905887cdf38a4d97c76`. Candidate replaces scalar delimiter scanning in long line comments, block comments and quoted strings with safe pinned memchr scans. Exact release System/Counting ELF disassembly confirms distinct implementations. Both ELFs produced identical output for 37 scenarios plus 22,143 boundary checks each. 999 system timings +222 counting records =1,221 total; all checksums, planned order and clean process groups verified. Raw SHA256 `7b278a5d0ea8dc3f9144cf371378d7f6e8b1c815be2a9dd7db4e952bb898be67` 1,771,615 bytes; complete `83336712093536622404c651b2b34c455f2d037f2949132ec2988d5a9b2f601f`. Product patch SHA256 `89ee387f96bcc1f93e735e6f1107137a07a58dca9d77fd787d7293141f4eaf46` remains parked. Per-case paired CPU/wall change = median B/(mean of two A controls)−1 across nine balanced triples. Negative faster; last column wins against both A.

| Case | CPU Δ | Wall Δ | Wins/9 |
|---|---:|---:|---:|
| empty | -28.8% | -7.7% | 6 |
| one | +9.1% | +8.0% | 3 |
| unknown | +1.5% | +0.4% | 4 |
| too-long-language | -1.2% | +0.5% | 6 |
| ordinary-rust | +9.7% | +9.9% | 2 |
| ordinary-js | +22.1% | +22.5% | 2 |
| ordinary-py | +19.4% | +19.5% | 1 |
| ordinary-sql | +1.0% | +0.3% | 4 |
| mixed-100 | +15.3% | +13.7% | 2 |
| mixed-1k | +3.6% | +5.2% | 2 |
| mixed-16k | +10.7% | +13.7% | 1 |
| dense-no-delim | +4.1% | +4.0% | 4 |
| many-short-comments | +15.3% | +15.3% | 0 |
| many-short-quotes | +13.9% | +14.0% | 1 |
| many-short-blocks | +55.0% | +55.1% | 0 |
| line-4k | -94.9% | -95.0% | 9 |
| line-16k | -96.9% | -97.3% | 9 |
| line-60k | -97.0% | -97.4% | 9 |
| line-unclosed-60k | -97.5% | -98.1% | 9 |
| block-4k | -98.8% | -98.9% | 9 |
| block-16k | -99.2% | -99.2% | 9 |
| block-60k | -99.2% | -99.2% | 9 |
| block-eof-60k | -99.2% | -99.3% | 9 |
| block-dense-stars | -99.3% | -99.3% | 9 |
| quote-4k | -98.2% | -98.3% | 9 |
| quote-16k | -99.0% | -99.1% | 9 |
| quote-60k | -99.1% | -99.2% | 9 |
| quote-eof-60k | -98.9% | -99.1% | 9 |
| quote-dense-escape | +239.4% | +246.3% | 0 |
| backtick-dense-lf | -99.1% | -99.3% | 9 |
| unicode-crlf | +15.9% | +15.9% | 0 |
| short-delimiter-edge | +11.3% | +11.2% | 2 |
| token-cap | +10.9% | +10.9% | 2 |
| at-byte-cap | -97.3% | -97.7% | 9 |
| over-byte-cap | +13.2% | -2.5% | 3 |
| held8-mixed | +4.2% | +4.2% | 2 |
| held32-token-cap | +6.8% | +7.2% | 2 |

Examples of median absolute CPU per operation: 60KiB line 40.83→1.23µs, block 356.96→3.39µs, quote 191.00→1.77µs; dense escape 109.06→354.90µs. Dense escape, short blocks/comments and Unicode CRLF exceed +5% adverse in all nine CPU groups; ordinary Python in 8/9, JS 6/9. No memory improvement: all 37 median requested heap peaks and timed/released PssAnon deltas match; held8/held32 peak 589,828/4,325,380 bytes; retired live returns baseline, release reduces baseline by identical 192/768 bytes for held-vector storage. Held32 anonymous delta 4,168→72KiB for both. Isolated lexer fixture, not whole-app Android/APK.

**Decision: HOLD, reject V1 as product patch, no retuning or native product testing, not counted.** Raw measurements and exact receipts retained; aggregate report only. No application source changes or upstream push.
