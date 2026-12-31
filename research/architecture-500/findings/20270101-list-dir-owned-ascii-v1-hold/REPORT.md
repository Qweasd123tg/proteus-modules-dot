# HOLD — Modules list_dir owned ASCII encoded-size witness V1
Architecture research, not a numbered accepted patch. **Do not apply V1.** Exact cumulative source and phase only; no native package, filesystem enumeration, whole-app latency, PSS/RSS, or model-frequency claim.

## Source and execution
- Actual Modules base `1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c`; Core pin `6b35ec528b44cf42c3fcd17206ced1f26d0efea5`, exact lock `00961c0075fdbba68eeced88b8c5f331fa6dbc2fe37cff1677bde4bb2df25640`, Rust1.100.1. Cumulative prerequisite chain #1320 → #1341 → #1420, then V1 product `4cf01b2c971b030f393a21f32388843bf3237daf20688d154fbe7f60b2dbc3a0`. Paths list.rs 8eb0e8a0→0c3a8460, util.rs e5c30700→2f751047 (visibility only).
- Source-linked fixture `521216d4d17d7558d19310c776bb61877df99f71b0949956514763e27e8a0e43`, manifest `014d16e52d21f4a3a641b9fc08ce2ea4e5fdcf9d4c089c2b5e43c12e5d116ebd`, guard `eed1f52c564eeb086f24aa4002448fe821dbf749398b961e74d1739e666b43ca`. Exact old/new encoder, real render_listing and size witness outside timing. Pre-admitted owned body/metadata clones outside CPU/wall clock (bounded batches). Stock SDK raw parity. Existing release dependency cache verified; fresh exact System and Counting ELFs linked locked/offline, actual serde_json1.0.151 features default,float_roundtrip,raw_value,std, no preserve_order; three pinned dependency artifact sets byte-identical. System `fcdcd43d574784e0849c0de65fd283af8535b82be731fcd2f38865cfa8b7b2a7` 2,088,960 B, Counting `80bb3a47eb25160225f479e9dfc85511762172911f3b820eb81ee28d54e968c3` 2,077,680 B. Both actual fresh compiler events, no stalled or reused old binary.
- Same exact ELF repeat after primary. Independently decoded/rehashed every stored stdout/stderr and matched reconstructed timing arrays exactly: 100 process records, 864 System timing rows, 64 Counting records (32 A/B arms, exact same counters both rounds). All 16 cases stock-byte parity in each ELF in each run, all exits0, zero stderr, truncation, failure or resource-stop. Minimum workspace 16,459,538,432 B, tmp 5,225,664,512 B, memory 9,631,580,160 B.
- Legal workload modeled by actual sorted list renderer, 4,096 entries ×240-byte names: raw 1,007,615 B, JSON output string 1,015,808 B, exact full reply 1,015,974 B. 4,097 enumerated entries retains sorted 4,096 + footer: raw 1,007,709 B, encoded 1,015,903 B, reply 1,016,110 B. Each component valid on Linux, both within actual 1 MiB output budget. Actual real-directory native test was written but not executed. Dense-escape case accepted 1,718 retained rows, raw 408,977 B, encoded 1,048,075 B, reply1,048,282 B. Direct no-escape threshold and nested ambiguous shell synthetic controls, not ordinary list_dir producer.
- Disposable checkout restored exact clean HEAD and all five source preimages, fixture removed; lock/manifest unchanged. Restore receipt `3b72ced2c68aae36d2ba6a67abbc2b9d9c7690ec7b7e99316577993f423220ed`. Prior #1420 phase receipts and ELFs preserved exact. Native gates intentionally skipped after HOLD.

## Phase outcome
For each case 18 paired trials across primary+repeat, nine balanced A1/A2/B triples each. A value = median of per-triple mean(A1,A2); B = median of B. Paired change = median(B/Amean−1), A/A = median absolute A1−A2 divided by Amean. These can differ from ratio of unpaired medians. Negative means lower CPU or wall. Allocation figures are requested extra live peak above prepared input baseline, not physical pages.

| Case | Combined CPU µs A→B | Primary / repeat paired CPU Δ% | Combined paired CPU Δ, B wins | A/A | Combined wall Δ | Requested extra peak B A→B |
|---|---:|---:|---:|---:|---:|---:|
| empty | 1.750 → 1.781 | -0.20 / -2.92 | -0.91% (10/18) | 6.69% | -0.38% | 1,038 → 1,038 |
| one-short | 1.867 → 1.868 | 1.02 / 0.51 | 0.82% (7/18) | 3.90% | 0.80% | 1,038 → 1,038 |
| ten-short | 2.743 → 2.710 | -2.16 / 0.16 | -2.13% (11/18) | 6.35% | -1.71% | 1,726 → 1,726 |
| ordinary200 | 16.580 → 16.575 | 4.87 / 1.78 | 2.32% (8/18) | 7.64% | 2.31% | 17,086 → 17,086 |
| medium512 | 63.765 → 63.450 | -1.44 / 8.45 | -1.06% (10/18) | 5.14% | -1.04% | 70,053 → 70,053 |
| mid1024 | 136.870 → 112.686 | -17.72 / -25.72 | -18.57% (15/18) | 6.36% | -18.49% | 139,686 → 27,049 |
| wide4096-short | 288.479 → 246.584 | -15.49 / -12.45 | -13.80% (18/18) | 3.22% | -13.78% | 295,334 → 33,193 |
| wide4096-long | 799.785 → 897.412 | 11.59 / 9.10 | 10.70% (1/18) | 6.69% | 10.12% | 1,016,230 → 33,193 |
| wide4097-footer | 794.475 → 888.186 | 9.99 / 11.39 | 11.16% (1/18) | 5.04% | 10.83% | 1,016,366 → 33,235 |
| wide-dense-escapes | 3707.202 → 1102.104 | -69.20 / -71.91 | -70.96% (18/18) | 5.39% | -70.93% | 1,048,538 → 664,139 |
| wide-unicode-first | 132.815 → 130.684 | -2.93 / -5.02 | -3.13% (12/18) | 7.15% | -3.36% | 139,687 → 139,687 |
| wide-unicode-last | 132.728 → 145.788 | 6.86 / 11.91 | 8.65% (1/18) | 6.74% | 8.70% | 139,687 → 139,687 |
| boundary-128k-minus | 81.687 → 81.535 | 5.00 / 5.35 | 5.18% (6/18) | 8.36% | 5.18% | 131,485 → 131,485 |
| boundary-128k-exact | 78.184 → 31.000 | -58.21 / -62.20 | -61.53% (18/18) | 10.14% | -61.55% | 131,486 → 1,693 |
| boundary-128k-plus | 81.233 → 29.380 | -64.07 / -64.28 | -64.17% (18/18) | 6.79% | -64.11% | 131,487 → 1,693 |
| ambiguous-slot | 133.717 → 144.647 | 9.50 / 9.41 | 9.46% (2/18) | 4.38% | 9.45% | 263,102 → 263,102 |

## Decision
The ownership cut is real in the allocator model: wide plain long 1,016,230→33,193 B extra peak (−983,037 B), footer 1,016,366→33,235 B (−983,131 B); same final retained bytes in both arms. But each grows cumulative requested allocation by 24,578 B and one allocation (the fixed chunk scratch), and the major representative plain paths repeatedly lose CPU. Wide long paired +85.039 µs (+10.70%, 1/18 wins); footer +88.906 µs (+11.16%, 1/18). Late-Unicode fallback +11.249 µs (+8.65%, 1/18); synthetic ambiguous output-slot fallback +12.984 µs (+9.46%, 2/18). Dense escapes, medium and short-wide genuinely improve in this phase, but do not excuse repeatable losses in the large plain and fallback controls. Constraint is safe architectural gain without persistent ordinary regressions. **HOLD V1, preserve evidence, do not count it.** No native semantic result or physical process memory claim.

## Evidence originals
Original raw file identities in actual isolated output directory (do not publish private absolute paths from argv/build logs; normalize separately with derivative hash):
- `out/system/fixture` 2,088,960 B SHA256 `fcdcd43d574784e0849c0de65fd283af8535b82be731fcd2f38865cfa8b7b2a7`
- `out/system/complete.json` 4,887 B SHA256 `6f48167653807e705465e440b6012881c480892b10184ab0e76905fc5b945b8c`
- `out/system/build.json` 179,608 B SHA256 `90d1f9f47b260b3332b67f5d386181afd913fe9fc8259f8b6af7a971a8b0cd07`
- `out/counting/fixture` 2,077,680 B SHA256 `80bb3a47eb25160225f479e9dfc85511762172911f3b820eb81ee28d54e968c3`
- `out/counting/complete.json` 4,889 B SHA256 `8f447c152356f46e4a77d590fdcca743d5d1e317c1b19dc2eeec3b815f62cecc`
- `out/counting/build.json` 179,635 B SHA256 `5af37f529c4abfb0681e0943421d6d4889e788046733074caba000cb53fc3774`
- `out/bench/complete.json` 711 B SHA256 `80665efb0465a6b5770729db3827bb739291e76760b25b1ea2f5c7d8dae8b81a`
- `out/bench/raw.jsonl` 92,288 B SHA256 `4ffe687f9fa9d63b0d97bc12617654509d6e01849988e2ba1d452f4a1ae1074f`
- `out/bench/timing.json` 70,229 B SHA256 `557fae700b70e95abab8ea8de0ffb969a9ec2b6db9e03223a3ffa6aae4d78c03`
- `out/bench-repeat/complete.json` 711 B SHA256 `b0a0c526e9c7bd37b4297fdc81613693e757cc826bc3dc0b816be64536cc4aba`
- `out/bench-repeat/raw.jsonl` 92,305 B SHA256 `eb08f89de106c3bbb9e20b173ccc44aa3d78e9de6775ef1c764e86ee1dc02b97`
- `out/bench-repeat/timing.json` 70,253 B SHA256 `92093e41539de5cbbfec507c6bc3ae8c72b9d3b6bff0e0cab9da34775b72e40b`

## Distinct follow-up hypothesis, not implementation
The rendered exact encoded-size witness can certify that all JSON escapes are only mandatory row tabs and LF separators: `encoded == raw + 2 + returned + returned.saturating_sub(1) + usize::from(truncated && returned != 0)`. Retained names are valid UTF-8, JSON string encoding cannot reduce raw length, fixed kinds and the current footer have no other escapes. The certificate also permits ordinary Unicode names without an extra ASCII check. After the existing unique SDK shell slot check, a direct backward delimiter writer can expand only tab/LF, using safe memrchr2/copy_within over maximal literal spans, rather than stock-encoding and copying every 4096-byte chunk through a 24 KiB scratch. Ambiguous slot should return original path before any certificate work; names needing additional escapes retain old formatter. This is an independent source proposal (no need to widen V1 or modify the shared helper), not measured or accepted.


Public evidence files are the matching primary/repeat timing and completion JSON, decoded stdout/stderr records (private local argv omitted), and public-derivative-manifest.json with exact original/reconstructed identities.
