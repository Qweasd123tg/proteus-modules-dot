# HOLD — JSON report wrapper borrowed string-table decoder (Composite V1)

**Not accepted, no numbered patch, no native B.** Exact source patch on Proteus-desktop-extensions `3c7dc2ac7e807c42d93db4c94d3239df0113e9bb`, tree `229ba2e8221ec6d3e3bd3cd3d9a1bf01ef761840`. Product patch SHA-256 `cdd216a36ce2bc0bb871178d893751c037c3365c5eeae903756f03eaf1240213`, 30,803 B, patch-id `61bf52298e887b90d1cdcc410bfda302cf7d3410`, 8 files/12 strict hunks. No app-main, Core, IPC, contract or pin changes.

## Architecture and experimental scope

Existing JSON renderer already borrows standalone inline string-table cells. This candidate applies the same typed table representation to a direct table child of a canonical Card/Stack report when source is >16 KiB and ≤256 KiB. Ordered sibling fields, filter semantics, source/memo lifetime, invalid-input reporting and ordinary fallback use the original catalog semantics. Its top-level lexical `"table"` presence hint scans a candidate wrapper before parsing. A late specialized parse/validation failure falls through to the authoritative generic catalog, i.e. may parse twice. These are actual source facts, not estimates of app frequency.

The fixture uses exact old/new catalog/inline-table parser and main JSON/memo branch, the same pinned SDK StringTable serializer and 8 KiB BufWriter write-frame code. Mounted content is represented by a count sink for the serialized **root + LF** only; parity captures bytes and exact errors. No wire envelope/ACK, thread, IPC, Desktop GPU/renderer/device, end-to-end latency, PSS/RSS or full extension throughput claim. Prepared source outside the timed phase, same image per System/Counting comparison, CPU5, Rust1.100.1 `20ddd01716a87c0fcf06ae4752d85a4abc15bcdf`, release opt=3/CGU4, separate actual System and Counting binaries, measured thread CPU and wall. Counting reports requested allocated bytes/calls (not allocator usable size or RSS), excludes retained source prepared before measurement. Both complete old/new materialization paths and ordinary/warm/error controls retained.

The original V1.1 fixture failed to compile because SDK's prelude `Result<S::Ok,S::Error>` was extracted into a package module importing the one-parameter anyhow alias. All 26 diagnostics were this same two signature collision (E0107×2, E0053×2, E0277×20, E0308×2). V1.2 fixture correction only qualifies `std::result::Result` in the two extracted StringTable signatures, +13 B each, no product/fixture scenario/lock/runner change. Original failed stage and logs preserved. Exact V1.2 sources and generated outputs independently rehashed (25 pre-receipt files, 619,578 B). Actual 26 locked rows, 24 Linux metadata nodes, 22 effective tree nodes, 21 dependency library/proc artifacts, 41 exact linked dependency files and 21 registry archive hashes. All dependency artifacts fresh in System and reused in Counting, both fresh root executables. No full native test gate was run.

## Measured target and decisive HOLD

- 4096-row Card (147,649 B source): median CPU 1,254.789 → 537.883 µs, paired −51.33%, 8/9 wins; additional requested phase peak 1,600,119 → 501,382 B (−1,098,737 B), 12,334 → 4,133 allocation/reallocation requests. Live delta 0 → 0.
- 1024-row Stack (37,044 B): 244.154 → 121.379 µs, paired −51.93%, 9/9 wins; requested peak 408,178 → 132,737 B, 3,115 → 1,058 requests.
- 4096 escaped rows (176,321 B): 1,272.011 → 910.179 µs, paired −29.11%, 9/9; requested peak 1,612,407 → 575,110 B; 12,336 → 8,231 requests. 4096 Unicode rows paired −50.24%, 9/9, requested peak 1,628,791 → 501,382 B.
- 1024 rows in two direct children: 550.913 → 331.621 µs, paired −40.91%, 9/9; peak 810,657 → 275,223 B.
- **Ordinary valid Card without a table (131,139 B): 69.356 → 78.917 µs, paired +11.78% CPU and wall, median A/A spread 3.87%, candidate above both baseline runs in 8/9 triples and no paired wins.** No memory gain: peak 140,401 B and 15 requests both. This is a legal ordinary report, not invalid or synthetic over-cap traffic.
- Other ordinary controls: late root type 37,009 B +4.69% CPU/wall, A/A 3.41%, above both 8/9; late literal hint 131,170 B +6.56% CPU/wall, above both 7/9, A/A 6.49%. Small late-hint +6.37% (low CPU sample). Tiny/empty/card-small/direct/warm results are noisy or no confirmed material gain/loss, no persistent heap increase. Threshold and 256 KiB cap parity intact.
- Invalid 1024-row late ragged, bad sibling, and trailing garbage render exactly the original error but cost respectively +50.73%, +48.70%, +55.48% paired CPU; about 1050 additional allocation/reallocation requests each, no peak improvement. This is consistent with the fallback doing redundant work, not a claim of codegen attribution. Over-limit 262,145 B retains original 72 B counted peak and one allocation; all native integration claims remain untested.

The ordinary no-table regression alone is decisive HOLD. Do not accept or send this product candidate to native B simply because the target wins. A new variant would need avoid full source hint scanning on ordinary large text without making successful report/error semantics less strict or adding a second expensive parse on malformed input. No repeat/tuning is needed absent a structural change.

## Complete phase ledger

Cumulative 1506 successful guarded child invocations: 98 parity cases × 2 artifact modes, 61 memory cases × 2 variants, 44 CPU cases × 9 balanced triples × 3 runs. All raw stderr empty, exit 0, own session/group cleanup no live descendants/errors; exact outputs/errors/feature-flip/recovery/memo/close parity; every measured Counting owner released to idle after drop. Source/inputs/ELF/dependency manifest and raw output SHA checked pre/post. All 44 summary medians and paired values independently recomputed from raw. Suite 127.718 s observed, not total application speed. CPU delta is median paired ratio vs mean of two independent A observations in that triple; absolute CPU values are separate medians. A/A spread is median max/min−1. "Above both" counts candidate CPU worse than each A; "wins" paired ratio below one. Low CPU sample = one whole sample <20 ms, don't use it as decisive. Columns timing in µs/render, source B; filter flag 0/1.
 
| Case | Source B | CPU median µs A→B | Paired CPU Δ | Paired wall Δ | A/A spread | Above both | Wins | Low CPU |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| cpu-cold:card:512:1 | 18625 | 128.226 → 63.381 | -49.92% | -49.99% | 6.01% | 0/9 | 9/9 | no |
| cpu-cold:card:1024:0 | 37057 | 238.604 → 114.077 | -51.85% | -51.87% | 2.6% | 0/9 | 9/9 | no |
| cpu-cold:card:1024:1 | 37057 | 265.497 → 158.025 | -52.26% | -52.26% | 20.65% | 0/9 | 9/9 | no |
| cpu-cold:card:4096:1 | 147649 | 1254.789 → 537.883 | -51.33% | -51.27% | 22.73% | 0/9 | 8/9 | no |
| cpu-cold:stack:1024:1 | 37044 | 244.154 → 121.379 | -51.93% | -51.93% | 3.06% | 0/9 | 9/9 | no |
| cpu-cold:escaped:1024:0 | 44225 | 297.663 → 199.562 | -33.03% | -33.01% | 1.83% | 0/9 | 9/9 | no |
| cpu-cold:escaped:4096:1 | 176321 | 1272.011 → 910.179 | -29.11% | -29.1% | 2.45% | 0/9 | 9/9 | no |
| cpu-cold:unicode:1024:1 | 44225 | 248.687 → 125.414 | -51.01% | -51.01% | 6.13% | 0/9 | 9/9 | no |
| cpu-cold:unicode:4096:0 | 176321 | 1046.08 → 525.554 | -50.24% | -50.24% | 4.94% | 0/9 | 9/9 | no |
| cpu-cold:two-tables:1024:1 | 81173 | 550.913 → 331.621 | -40.91% | -40.92% | 5.59% | 0/9 | 9/9 | no |
| cpu-cold:tiny:1:0 | 30 | 0.638 → 0.625 | -3.65% | -3.64% | 9.62% | 3/9 | 6/9 | no |
| cpu-cold:empty-card:0:0 | 42 | 0.74 → 0.828 | 8.53% | 9.67% | 12.69% | 6/9 | 3/9 | no |
| cpu-cold:card:1:1 | 229 | 3.514 → 3.508 | 0.34% | 0.34% | 7.0% | 2/9 | 4/9 | no |
| cpu-cold:card:64:1 | 2497 | 19.236 → 20.152 | -2.78% | -2.82% | 6.96% | 4/9 | 5/9 | no |
| cpu-cold:direct:1:1 | 108 | 1.665 → 1.573 | -2.55% | -2.57% | 3.94% | 3/9 | 5/9 | no |
| cpu-cold:direct:64:1 | 2376 | 18.327 → 17.804 | 7.01% | 7.0% | 13.91% | 5/9 | 4/9 | no |
| cpu-cold:direct:1024:1 | 36936 | 112.9 → 114.172 | 1.39% | 1.35% | 4.96% | 5/9 | 4/9 | no |
| cpu-cold:direct:4096:0 | 147528 | 509.925 → 522.427 | 2.0% | 1.95% | 11.51% | 5/9 | 4/9 | no |
| cpu-cold:direct-rows:1024:1 | 36936 | 111.598 → 108.542 | -2.64% | -2.65% | 3.32% | 3/9 | 6/9 | no |
| cpu-cold:named:1024:1 | 36988 | 112.914 → 115.368 | 2.36% | 2.38% | 3.11% | 5/9 | 4/9 | no |
| cpu-cold:no-table-text:512:1 | 16451 | 9.707 → 10.515 | 6.88% | 6.84% | 8.98% | 5/9 | 1/9 | yes |
| cpu-cold:no-table-text:4096:1 | 131139 | 69.356 → 78.917 | 11.78% | 11.78% | 3.87% | 8/9 | 0/9 | no |
| cpu-cold:no-table-many:512:1 | 32809 | 240.134 → 241.246 | 0.59% | 0.59% | 2.56% | 4/9 | 4/9 | no |
| cpu-cold:no-table-many:1999:1 | 127977 | 1061.552 → 1078.217 | 0.1% | 0.08% | 2.34% | 4/9 | 4/9 | no |
| cpu-cold:hint-early:512:1 | 16485 | 10.293 → 10.453 | 0.4% | 0.4% | 4.02% | 2/9 | 4/9 | yes |
| cpu-cold:hint-early:4096:1 | 131173 | 72.418 → 72.762 | 1.15% | 1.15% | 4.58% | 4/9 | 4/9 | no |
| cpu-cold:hint-late:512:1 | 16482 | 10.236 → 10.896 | 6.37% | 6.36% | 5.15% | 7/9 | 0/9 | yes |
| cpu-cold:hint-late:4096:1 | 131170 | 73.431 → 79.381 | 6.56% | 6.56% | 6.49% | 7/9 | 1/9 | no |
| cpu-cold:nested-card:1024:1 | 37039 | 253.129 → 249.686 | -2.51% | -2.51% | 10.57% | 1/9 | 6/9 | no |
| cpu-cold:nested-tabs:1024:1 | 37035 | 251.16 → 270.935 | 5.46% | 5.46% | 6.96% | 5/9 | 4/9 | no |
| cpu-cold:tabs-root:1024:1 | 36993 | 235.996 → 239.617 | 1.88% | 1.89% | 4.42% | 3/9 | 3/9 | no |
| cpu-cold:late-root:1024:1 | 37009 | 234.967 → 248.503 | 4.69% | 4.69% | 3.41% | 8/9 | 1/9 | no |
| cpu-cold:late-child:1024:1 | 37057 | 235.57 → 234.012 | 1.24% | 1.24% | 1.17% | 5/9 | 4/9 | no |
| cpu-cold:direct-late-type:1024:1 | 36936 | 237.115 → 245.63 | 2.55% | 2.54% | 6.98% | 5/9 | 4/9 | no |
| cpu-cold:threshold-equal:64:1 | 16384 | 30.608 → 30.867 | -0.8% | -0.57% | 2.78% | 4/9 | 5/9 | no |
| cpu-cold:threshold-plus:64:1 | 16385 | 29.424 → 20.457 | -29.58% | -29.7% | 3.28% | 0/9 | 9/9 | no |
| cpu-cold:duplicate-root:1024:1 | 37072 | 241.425 → 236.56 | -2.31% | -2.11% | 1.03% | 2/9 | 6/9 | no |
| cpu-cold:duplicate-table:1024:1 | 37076 | 239.124 → 245.9 | 3.34% | 3.34% | 1.41% | 5/9 | 4/9 | no |
| cpu-cold:ragged-late:1024:1 | 37039 | 202.329 → 300.352 | 50.73% | 50.75% | 3.36% | 9/9 | 0/9 | no |
| cpu-cold:bad-sibling:1024:1 | 37024 | 195.895 → 296.101 | 48.7% | 48.67% | 4.75% | 8/9 | 0/9 | no |
| cpu-cold:trailing:1024:1 | 37058 | 189.036 → 294.229 | 55.48% | 55.48% | 3.03% | 9/9 | 0/9 | no |
| cpu-warm:tiny:1:0 | 30 | 0.114 → 0.12 | 2.05% | 2.06% | 6.25% | 4/9 | 4/9 | yes |
| cpu-warm:card:64:1 | 2497 | 2.553 → 2.541 | -4.33% | -4.32% | 4.09% | 2/9 | 7/9 | yes |
| cpu-warm:direct:64:1 | 2376 | 2.438 → 2.364 | -2.04% | -2.04% | 4.33% | 1/9 | 8/9 | yes |

## Exact provenance

- System ELF SHA `c4223bd71cb2bfac4731631ae34a87f8f27729d57b1f76b90d132b6e7d3b4de3` (1,119,712 B); receipt `56d95eef089da3ac084a43bc24c6a70d54e82c446bd14aa44fd2e1ccbcc8114a`.
- Counting ELF SHA `df8c9498d1401d67f41e5d4ccc455592a01e144f18684cddd0fdc3f3912ab3ad` (1,151,664 B); receipt `bf0e6be3d5e6be463f6e2e30f3134dfcfb93a7f1786dfd00008aa125749ad12c`.
- Dependency manifest (24,753 B) `84a3cbb512e49edc5f8df3009dbce86522bbe86adac0b28d1bcaf57613d96c69`. Source manifest `d517726a91fda8681536afdab255eb1331fedfcf28868f9b5a80c3e7d69de3f4`; fixture `900d0b276d7d707ad20457e6024a638b6a3b0aa20e0cd8fc4d4a6c27a0d1f5b2`; guard `f4a9ce63cd4c84119803944c63f4f35c40fae90b23ffb9399fd44f2f9dc6bc4c`; runner `23f13a3cbc60138d5a2a733c06421b432e353192be1e71eeeb90c09ee2562454`.
- Exact original materialization receipt (4,966 B) `112139ef51ff7fab3425cca04f8e3519798824cd89a6394e2d37bfaa5c7dd232`.
- Exact primary `completion.json` (14,471 B) `40022a1a8c5ea8964c49cde12dbcffbe205bd8bb5e04fec8715c75de98ec0b8c`; `summary.json` (53,019 B) `dae7b1079c765a5ba5184605aae3efa53cbbe41772bc4870b5868bf7cbb3367c`; `results.jsonl` (1,002,310 B) `170e5f3be59bb1c6831324dd8a2a685b0ce99dd529ba98a79b3d44ba4a42b71b`; plan (42,749 B) `41144cb6c63c877141e79957896bdab2c2934b47a67ac806b5ee6c913be68681`. Raw result includes experiment data, cleanup and resource samples, not real user content. If publishing normalized path-safe derivatives, label observed original hashes separately; never claim derivative bytes are originals.
