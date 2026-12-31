# DOT #1420 — file-tools: move validated metadata instead of copying it

**Phase GO and all four native semantic gates PASS.** The timed phase excludes actual rg, workspace/canonicalization, JSON decode, cumulative #1341 encoder, complete tool/app or physical RSS/PSS measurement. Source path tool/file-tools/src/{find.rs,util.rs}, clean Modules1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c; actual pinned Core6b35ec528b44cf42c3fcd17206ced1f26d0efea5, serde_json1.0.151 with actual features default,float_roundtrip,raw_value,std and no preserve_order. Safe Rust production metadata ownership moves original validated Values after Command owns arguments; no capture, validation order, limits, schema, wire, IPC or Core changes. Exact c637de3a02909a9684d031cc1abeaaf38b83a22e46ff9d59b5ea8cef9075e3df, fixture f18b1f416e8a2e6b688e422df7da6ad887b81b5427e284f1b4b938dd6c16f716, feature guard3755098cd6c2b26e0857be9fdc1dc0e9c1b199a302aa7378ca03016e9e8cfafa; both source post/reverse and lock verified.

Fresh same-image optimized System ELF b3114bebe01ea532c30f44ba34d93c2976e3ff518724fa18d06834bbf3109f0d, Counting ELF7ed29fbe708a57c1e193f0a95b24cbd94690fc3f5545382cf687da1535288c51, actual dependency files identical. Both serial series raw hashes exact, first89d1d37349c50c3cf6e414aeb269f9e1c1e7fcec401168325e27e57c3c46f136, repeat71724747ba03c33a6d7e96af7ca795bd89ade042fc0ddf36c143bc8b2936c27d. Both raw47 records (94 total), every command/CPU5/guard/exit/stdout SHA/empty stderr, 405 rows each, all810 timing rows reconstructed raw exactly, parity15 cases each with exact same response A/B and both ELF parity, 30 separate Counting A/B records each, all60 valid and exactly equal between series. No hidden rows. Min repeat workspace17541238784B/tmp5225664512B/mem9681002496B; guard all pass. Exact source, both timing files, and public-safe derivatives preserving every decoded stdout and original raw hash are in the DOT evidence directory.

Combined 18 balanced brackets per scenario. A=median per-triple mean(A1,A2); B=median per triple B. Paired effect = median(B/meanA−1), AA = median abs(A1−A2)/meanA, wins = B<meanA out of18. All ns/call, phase-only hot owned input clone prep outside clocks.

| case | A CPU ns | B CPU ns | paired CPU % | AA % | wins | paired wall % |
|---|---:|---:|---:|---:|---:|---:|
| missing |2764.824|2842.921|+1.883|1.869|4|+1.873|
| empty |2943.738|2887.331|−0.799|4.809|11|−0.804|
| one |3160.322|3161.600|−0.572|1.504|10|−0.567|
| eight |6876.399|6528.331|−10.428|5.572|16|−10.428|
| wide128 |60654.422|49115.404|−20.495|4.093|18|−20.512|
| wide500-codemode |212773.312|172981.197|−18.771|5.298|18|−18.776|
| wide4000 |1760637.965|1365228.367|−21.348|4.318|17|−21.350|
| bad-wide4000 |259366.621|117404.117|−57.059|7.000|18|−57.079|
| bad-array |1511.238|1512.677|−1.098|3.343|12|−1.519|
| bad-max-first |1526.030|1549.958|+2.812|3.081|5|+2.821|
| missing-pattern-first |1370.521|1362.499|−1.767|3.639|12|−1.763|
| escaped |4282.690|3911.582|−7.517|5.209|17|−7.513|
| wide500-codemode-large-output-control |325999.652|278137.856|−14.737|3.011|18|−15.031|
| wide4000-nohit |1694821.375|1359129.485|−20.081|2.493|18|−20.145|
| wide4000-large-output-control |1896064.867|1485698.578|−21.065|4.419|17|−21.064|

Legal producer shape 500 exclusions 65,409B args under code_mode65,536 (501=65,540 over), synthetic no claim of model intent/frequency. Actual repeat target210917→170290ns paired−18.041%,9/9; first−19.385%,9/9. Combined target212.77→172.98µs, paired−18.77%,18/18, wall212728.748→172947.383ns−18.776%. Counted phase calls3057→2053 (−1004), cumulative requested569821→414373 B (−155448), extra requested peak288227→131815 B (−156412; −54.3%); all counts exactly repeat and retained/after-drop live identical. Wide4000 conditional direct stress (not code_mode legal) paired−21.35%,17/18, calls24062→16058, cumulative3500941→2253493 B, extra peak1773443→613589 B. Large 500 output synthetic phase combined−14.737%,18/18. Actual root UI/full app prevalence unknown.

Ordinary controls disclosure: bad-max-first first +3.118% vs AA1.691, repeat+2.505% vs AA6.823, combined+2.812% within AA3.081, wins5/18; absolute combined median +23.928ns. Missing first+0.708 vs AA1.619, repeat+3.704 vs AA3.245, combined+1.883 near AA1.869, wins4/18 (possible small adverse), absolute +78.097ns. Neither is material (<0.1µs phase per request), not claimed accelerated. One repeat+4.691 vs AA3.694 but combined−0.572/AA1.504. Other controls neutral/improve. Ordinary requested cumulative increase despite lower peak/calls: missing2426→2730, empty2417→2727, one2641→2881, escaped2894→2944, bad-array2224→2234; latter extra peak1720→1730B. All retained/after-drop values equal, no physical peak claim. A/A noise and actual ordinary tiny absolute differences disclosed; no more tuning justified by current evidence. The exact native clean and cumulative four serial mode gates have since passed, as documented below.


## Native semantic gate — all four runs PASS

| Scope | serde_json feature | Registered and passed | Failures / ignored |
|---|---|---:|---:|
| Independent clean patch + diagnostic tests | default | 98 | 0 / 0 |
| Independent clean patch + diagnostic tests | preserve_order | 98 | 0 / 0 |
| Cumulative #1320 → #1341 → exact rebased V2 + diagnostic tests | default | 100 | 0 / 0 |
| Cumulative same | preserve_order | 100 | 0 / 0 |

396 passing test instances across four separately gated builds, not 396 unique tests. Actual pinned Rust1.100.1, exact Core6b35 and serde_json1.0.151 feature artifacts, exact official static ripgrep15.2.0 SHA e62198eb19b136b88c330af83647b5a962cb99b6b1f066758568f12de1974849. Actual large 500 exclusions / 192,999 raw bytes output and escaped 1 MiB direct module cap tests passed in all modes, plus wide direct 4000, cancel, malformed late, NUL, symlink and validation order. Cumulative also covers #1320/#1341 encoder/rollback tests. All four fresh native artifact and complete receipts, test names, raw list/results and post/reverse source verified independently; detached source clean and exact original Modules1e0/lock restored. No app branch edits. Native semantics do not measure native tool CPU or cumulative #1341 performance.

Apply either the numbered independent clean patch (source files find.rs and util.rs) OR the separate cumulative rebase in the evidence directory if #1320 followed by #1341 is already integrated. Do not apply both. Test-only supplemental patches are separate diagnostic fixtures, not product patches. Cumulative patch SHA 60145d53a89aec45c91ce688377d5355fe430c9d403e1a8611a23c04a37c9ee2. Native artifacts/receipts: clean default complete ec6a5ac6f8b0a8b60bd4fb9ae3f642d7653e19c8282a981257f8096ac6b7bc4a; clean preserve_order 5c30c4362a3afa52b0fbfd9c853e170a6c88c18f37461b858bd4ccea0395f1b8; cumulative default e655e0e7dfd26131ca047152fd61634c50040663ea4c44c202669a7c9c2d3013; cumulative preserve_order aeda2af8b4e18256f608c30506046cec2ad2bdd9e2c430c07bf62a994ee71908. Full public-safe derivative native audit and exact output/list hashes included in the [evidence directory](../../../research/architecture-500/findings/20270101-modules-find-files-owned-metadata-v2). The source-linked clean phase result is not an end-to-end tool or application CPU/PSS measurement; actual request frequency is unknown.
