# HOLD — Modules list_dir literal-separator certificate V2
Architecture research, no accepted patch/number. **Do not apply V2.** V1 is separately HOLD. Exact standalone source and encode phase only; no native package, physical PSS/RSS, full tool/application latency or actual workload prevalence claim.

## Source and execution
Actual clean Modules `1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c`, tree2141edae…, pinned Core `6b35ec528b44cf42c3fcd17206ced1f26d0efea5`, lock `00961c0075fdbba68eeced88b8c5f331fa6dbc2fe37cff1677bde4bb2df25640`. Rust1.100.1, existing memchr2.8.0. V2 exact independent clean patch `ab75c73bee1d9591ba959b177a43c7cce18474d3edc9b70e63577f35cad55f32` 13,475 B, list.rs8eb0e8a0→62a17c36. No V1 dependency; prior accepted #1320/#1341/#1420 leave this preimage unchanged.
- V2 uses certified exact encoded length and returned/truncated row count, after unique SDK output-slot witness, to prove all escapes are mandatory tabs/newlines; direct safe backward copy spans, no shared scratch or ASCII scan. Source model 32,820 cases/16,816 certified byte splices, not native execution.
- Actual fixture `d6407af98ddb03f55997e8ca8deb9e8e70e54f75fd4545df46469334d5472750` (20,517 B), manifest `fd38f53bf5c43e09a3af71e2d1f9512854efc31c5ee79666317e0825c60f5c89`, guard `ce852224dbb61464db5d706c5eb0080ea8b73e8faed139d30bec43b8ee9da4f0`. Exact old/new encode functions, actual renderer/size witness and prepared ownership outside clocks. Legal raw threshold 1024 rows, long UTF-8 and ASCII both exactly 1,007,615 B raw, 1,015,808 B encoded. Footer raw1,007,709/encoded1,015,903. Synthetic ambiguous nested metadata control, dense and one early/late extra escape old fallback.
- Actual pinned release System ELF `2107f75bd0ab6e602252c2c05aeddaa676bee9e01d681ffc262eb03f86778d37` 2,096,504 B and Counting `6242bc74cbd507de97c5b7b94dcabaf43e4d5fc72586d4ce7114338439f80e5e` 2,087,016 B, fresh exact linked bins, same actual cache dependency artifacts (serde_json1.0.151 default,float_roundtrip,raw_value,std, no preserve_order; Core6b35, json-byte-count and memchr2.8.0 verified byte hashes). Separate System timing/Counting allocator, locked/offline. Same exact ELF repeat.
- Independent rehash/reconstruction of every decoded stdout/stderr: 130 process records, 1,134 timing rows, 84 Counting records (42 arms identical repeat), 21 parity cases exactly equal stock in both executables both rounds. All exits0, zero stderr/failure/truncation/resource-stop. Minimum sampled workspace 16,204,460,032 B, tmp5,225,664,512 B, memory9,613,955,072 B. Actual disposable checkout fully restored clean and lock/manifest unchanged, no temporary bin. Restore receipt `0d12e88e0472b178ec475be3d800ce14ff94a866d194ab4cb382ee8a01ddb59b`. All prior V1 and #1420 evidence bytes reverified untouched. No native test execution.

## Exact phase results
Combined 18 paired trials (nine balanced A/A+B triples each run). A = median per-triple mean(A1,A2), B = median B; paired % = median B/Amean−1. A/A = median abs(A1−A2)/Amean, not ratio of unpaired medians. Negative is lower CPU/wall. Allocation peak is extra requested logical live bytes above prepared input baseline, not physical memory.

| Case | Combined CPU µs A→B | Primary / repeat paired CPU Δ% | Combined CPU Δ, wins | A/A | Combined wall Δ | Requested extra peak A→B B |
|---|---:|---:|---:|---:|---:|---:|
| empty | 1.732 → 1.766 | 0.36 / 3.09 | 0.78% (7/18) | 2.62% | 0.74% | 1,038 → 1,038 |
| empty-footer | 2.180 → 2.175 | 0.77 / 0.02 | 0.39% (8/18) | 3.54% | -0.02% | 1,214 → 1,214 |
| one-short | 1.948 → 1.851 | -5.40 / -3.01 | -4.45% (15/18) | 3.75% | -4.66% | 1,038 → 1,038 |
| ten-short | 2.603 → 2.496 | 1.07 / -6.50 | -4.95% (13/18) | 10.83% | -4.97% | 1,726 → 1,726 |
| ordinary200 | 16.239 → 16.201 | 0.67 / 0.32 | 0.50% (7/18) | 5.13% | 0.58% | 17,086 → 17,086 |
| medium512 | 64.396 → 63.283 | -0.57 / -1.44 | -1.01% (10/18) | 5.94% | -1.02% | 70,053 → 70,053 |
| mid1024 | 134.626 → 59.174 | -55.99 / -57.03 | -56.26% (18/18) | 6.31% | -56.27% | 139,686 → 2,471 |
| wide4096-short | 361.624 → 177.151 | -46.39 / -37.86 | -43.58% (18/18) | 6.89% | -43.56% | 295,334 → 8,615 |
| wide4096-long | 811.935 → 409.715 | -53.88 / -54.54 | -54.21% (18/18) | 10.00% | -54.22% | 1,016,230 → 8,615 |
| wide4097-footer | 821.978 → 392.350 | -53.05 / -49.38 | -52.48% (18/18) | 7.60% | -52.49% | 1,016,366 → 8,657 |
| wide-dense-escapes | 3893.953 → 3823.129 | -1.65 / -0.65 | -1.15% (11/18) | 4.01% | -1.15% | 1,048,538 → 1,048,538 |
| wide-unicode-first | 136.460 → 62.443 | -56.08 / -55.22 | -55.52% (18/18) | 4.80% | -55.53% | 139,687 → 2,471 |
| wide-unicode-last | 141.360 → 59.197 | -56.46 / -57.16 | -56.81% (18/18) | 4.91% | -56.83% | 139,687 → 2,471 |
| wide-unicode-long | 833.678 → 1322.176 | 59.67 / 61.29 | 60.20% (0/18) | 4.87% | 60.20% | 1,016,230 → 8,615 |
| wide-unicode-footer | 819.757 → 1336.084 | 58.26 / 63.47 | 59.10% (0/18) | 2.75% | 59.11% | 1,016,366 → 8,657 |
| wide-escape-first | 841.317 → 813.017 | 0.73 / -5.25 | -1.46% (11/18) | 7.91% | -1.45% | 1,016,231 → 1,016,231 |
| wide-escape-last | 852.490 → 890.710 | 5.19 / -0.20 | 4.48% (8/18) | 8.95% | 4.47% | 1,016,231 → 1,016,231 |
| boundary-128k-minus | 124.164 → 127.769 | -5.67 / 7.05 | 1.47% (8/18) | 7.73% | 1.28% | 133,542 → 133,542 |
| boundary-128k-exact | 125.661 → 59.773 | -50.42 / -56.11 | -51.42% (18/18) | 13.65% | -51.43% | 133,543 → 2,471 |
| boundary-128k-plus | 114.422 → 60.019 | -42.46 / -48.68 | -46.51% (18/18) | 6.13% | -47.05% | 133,544 → 2,471 |
| ambiguous-slot | 140.219 → 134.174 | -3.35 / -0.38 | -2.34% (12/18) | 7.19% | -2.34% | 263,102 → 263,102 |

## Decision
V2 solves the V1 plain path's extra scratch and CPU problem: wide ASCII long 1,016,230→8,615 B requested extra peak (−1,007,615 B), footer 1,016,366→8,657 (−1,007,709 B), same 22/24 calls, same cumulative requested bytes and final retained size. Wide ASCII −54.21%, footer −52.48%, middle −56.26%, short-wide −43.58%, all 18/18. Single early/late Unicode in otherwise ASCII listing also improves. Dense and ambiguous fallback mostly neutral, no stable broad ordinary degradation in those controls. But all-long Unicode names (same total raw bytes and row delimiters as ASCII) lose +60.20% CPU, 0/18 wins, paired +480.798 µs; Unicode footer +59.10%, 0/18, paired +507.147 µs. This real legal producer class cannot be dismissed. **HOLD V2; do not count or run native acceptance.** Exact raw equality is necessary, not enough.

Likely underlying content-sensitive cost: V2's final checked String::from_utf8 scans the entire final wire, including multibyte UTF-8; baseline serde_json already writes valid literal UTF-8 fragments (pinned serializer escape-run implementation). ASCII and Unicode long fixtures have identical byte lengths/separators and allocation metrics, so delimiter scan/copy volume is equal by source arithmetic. This is a plausible attribution, not isolated CPU profile/proven cause. Next distinct safe source proposal: fuse ASCII literal proof into existing name size counting, avoid rereading final output. While ASCII prefix still possible, count a name by exact `name.len()` only if one combined safe byte predicate proves ASCII/no other escape; at first exceptional name resume original stock count forever, retain certified-prefix count for exact rollback/footer. Restrict direct writer to verified retained ASCII prefix and existing size/unique slot. Measure actual renderer+encode together because V3 changes count pass; separate encoding diagnostics and all Unicode/ordinary/fallback controls. No unsafe/pin changes.

## Evidence originals
Original relative file identities in isolated phase output, no private absolute paths here. Raw logs/argv may contain private build paths; publish derivative with redacted path fields and separate SHA if needed.
- `out/system/fixture` 2,096,504 B SHA256 `2107f75bd0ab6e602252c2c05aeddaa676bee9e01d681ffc262eb03f86778d37`
- `out/system/complete.json` 5,608 B SHA256 `a435b708dd791eeced5f4f3d00f6fd1dcc0f870b371914b04aebf41abde1251b`
- `out/system/build.json` 179,645 B SHA256 `08b320b3a15928841d556e9b2627ed938db5cbbec1bbe47c16692ec578c7c048`
- `out/counting/fixture` 2,087,016 B SHA256 `6242bc74cbd507de97c5b7b94dcabaf43e4d5fc72586d4ce7114338439f80e5e`
- `out/counting/complete.json` 5,610 B SHA256 `83d01aa40be8f7a638a715abe076489435601d23f102871085225b2bcb53c0af`
- `out/counting/build.json` 179,673 B SHA256 `81080a604496756fcbdfab4b55825b6e8ccd4ca38b59fae2d54a4883096d516b`
- `out/bench/complete.json` 711 B SHA256 `eaab2ccec7952832284fef89fb7868b7b8e1d20ca61be3086e53991f10a4e135`
- `out/bench/raw.jsonl` 121,991 B SHA256 `5b8bf9ce219137cdefffa9d772dccff817e9a240944243570bc0f94d1a3898a8`
- `out/bench/timing.json` 92,745 B SHA256 `040fafd863bc2013201a34971ff329109c8499d915c086cadcd0972c463a2e1e`
- `out/bench-repeat/complete.json` 711 B SHA256 `f57f049e5cdaa3795671759b978330d45472ca314fc6234741a8b1a8f4c6d50c`
- `out/bench-repeat/raw.jsonl` 121,971 B SHA256 `65bf1581f62b80eebf6b4ada43e196d489be4fa0e27159e5d27ee63eb7fbe305`
- `out/bench-repeat/timing.json` 92,714 B SHA256 `233002f2c6981dfa05745b4f5650c7ca8f8fe76d99a6cf89a2b53e32680b801c`


Public decoded evidence omits private local argv; manifest records original/decoded checksums.
