# Mermaid workload applicability (SVG raster key V1)

**Result: workload qualification complete; product HOLD.** This supplement to DOT draft #3261 verifies that the long, equal-length, late-diverging SVG pattern measured in the isolated key-comparison phase can arise from the actual pinned local Mermaid renderer. It does not measure rendering, cache hits, end-to-end speed, CPU, allocation counts, peak memory or FPS.

## Exact provenance

- Extensions pin: `105848cb1b6cc275671f92dd2c02395e08a7fd0a`.
- Pinned worker SHA-256: `9b545b6cee750d8698de29d18937a9aa3c1c42fefeb0d49db63801b1ced338d0`.
- Pinned theme SHA-256: `d893e1d321df658f0cf376fa52a83467262a10af25159127c60077d25b6ebe97`.
- Pinned bundled Pele SHA-256: `3199344e7a90c6a585a6352954cd2797279d033e8d078b0e2eeb1dcb1426c766`.
- Node 24.24.0 SHA-256: `564f3d4289b0ce68b048c6ec3555e7b37154ff4419409c7f1319ab211609d9cd`. Packaged flags: `--max-old-space-size=96 --no-addons`.
- Fixture SHA-256: `95de31b22dfee5a79d4112cc422d3c61ab166738291160f5b6323c726be5ce59`; corpus manifest SHA-256: `4cf4252f0c4717dd7f8ebeb4a35c94f898780ca9acb33719a055237ead1110f4`.
- Supervisor V1.1 SHA-256: `599b0c8cf1dc2c123ff5952ea89619e660ee5a24801adddff4943d4716d946ba`; run manifest SHA-256: `33278314aa5f5fbcfd9e19508e4d986ef46132764db9299f8b199e179df63da9`.
- Completion receipt (772 B) SHA-256: `8cf31f1251d198a4cf330ec75c31dd3bbb5a6e4ecaa4b4558d080c975132973d`.
- Raw **metadata-only** output (51,008 B) SHA-256: `322d6fd00beaf65391a95e16cb02a698728904839cbc077962506b7c4c57f097`.
- Qualification summary (948 B) SHA-256: `629cfb182cd764bd012604afabe3978485d48d467fac28caab8554ab3c2529c7`.

The one-child run called the real pinned renderer directly using deterministic generated local diagrams; it did not run the worker CLI or native cache. A separate read-only review verified all seven corpus input hashes, four supervisor input hashes, the original five copied worker files, the runtime, the receipts, source identities, exact row types, pair roster and cleanup. Exit code 0; stderr empty; no surviving owned child; no renderer rejections or unexpected files.

## Observed SVG properties

All **35/35** cases rendered: 32 primary cases, plus three duplicate inputs. All three duplicates were identical by the fixture's direct Buffer comparison and identical metadata. All 112 within-group unordered primary pairs were checked. The three fixed-geometry groups vary only the final same-length ASCII label; mixed geometry varies edge count. “Qualifies” means distinct SVG bytes, equal SVG byte length, both at least 32 KiB, and at least 32 KiB exact common prefix.

| Group | Primary renders | Bytes per SVG | Group SVG bytes | Reported width × height | Shared prefix (bytes) | Qualifying pairs |
|---|---:|---:|---:|---|---:|---:|
| Small, 4 edges | 8 | 2,423 | 19,384 | 640 × 62.629969 | 2,401 | 0/28 |
| Medium, 96 edges | 8 | 42,953 | 343,624 | 640 × 3.110099 | 42,931 | 28/28 |
| Large, 256 edges | 8 | 114,638 | 917,104 | 640 × 1.172362 | 114,616 | 28/28 |
| Mixed, 4–256 edges | 8 | 2,423–114,638 | 272,552 | 640 × 1.172362–62.629969 | 81–82 | 0/28 |

**56/112** pairs qualify, all also with identical reported dimensions within the medium or large group. Their compared strings agree until the last 22 bytes (99.9488% and 99.9808% common prefix, respectively). The mixed group has three long outputs but no qualifying pair. All 35 rendered outputs were within the conservative 360,277-byte raw candidate limit. This is not the worker's complete cache accounting.

The fixture compared actual emitted UTF-8 buffers and stored only hashes, lengths, prefix offsets and dimensions; the independent review verified the consistency and identity of that metadata, not the emitted byte strings a second time. No raw SVG is included.

## Decision and limits

This makes the isolated SVG key comparison workload plausible for Mermaid-generated sources; the synthetic same-length late-prefix case is not merely arbitrary padded SVG. It does **not** establish how often such variants are resident or compared in a user session, whether they share actual native raster dimensions, or whether the native renderer benefits. Reported dimensions are only metadata. No inference about cache capacity, charge, leases, speed, allocations, memory or GPU is made.

Draft #3261 therefore remains **unaccepted, product HOLD**. Its large isolated phase gains and disclosed ordinary short-icon directional risks are unchanged. Native product validation and ordinary-control risk resolution are still required.
