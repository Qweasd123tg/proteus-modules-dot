# Android covered-table selection V1: measured HOLD
**Not accepted; not a production patch or native Android render benchmark.**

## Scope and immutable identities
- Android baseline commit `5abc0eed3b85dd504965d51273768bc313cac695`, file `gpui-lab/src/ui/transcript/rich.rs`.
- Original blob `1feb31103111032dd1875b65e1f3ecf994f2b2e8`, candidate blob `68f0b83956ca031017b66258ba006cde95c33a82`, candidate diff SHA-256 `0b34646906164472f6374f3456fe7bef3b0d56f77c78323f864178aa214ed871`.
- Source manifest SHA-256 `4197b9ef85345544e3aa799fb5cc8d02bb1eb07974a6b8b08c0f046f48a9a942`; fixture source SHA-256 `518e80562bb455cb61ec6efd6d9c3171d2d147b12de58bbb9b660ae22b274e0d`; exact candidate helper extraction SHA-256 `4eea1477bf50c6df80e9a4ee7ed7088bfc5f8a0b9eb15819837ca1f80408fdf7`.
- System fixture ELF 4,538,280 B, SHA-256 `b153da70e0b23bf255c1609d18c30700a0cac26eac100e890241d499c871ff85`; extracted test ELF 7,195,032 B, SHA-256 `4bec16fa4759dcdfd04ea0f1f7b21496d91fcafc5fe4eab2155285b919f2904a`. Both identify Rust 1.100.1 (20ddd0171), LLD 23.1.5. Actual separate timed A/B symbols and calls were independently inspected; A includes memcpy, Count branch in B's shared push helper contains only byte-count addition. That helper remains out of line in the fixture. This is codegen evidence, not proof of regression causality.
- Test stdout SHA-256 `21d86c9929fa786957a5eaa8d06a9333e1e9884d584075937e852798a6f7e04b` (one extracted test passed, 2,275 selected-range checks). Roster SHA-256 `ff2ddca9a7328ee93d432b6407fde0c3866cd122d879bbf23952aa54123b7b96`; parity SHA-256 `65a09c98c8bcf405bbe92e071802b76d764a9db8132eeebaf2df3058f9a201d0`. All 52 case outputs and 26,044 cell traces passed exact parity; independent regeneration of byte offsets, UTF-8 boundaries, keys, and checksums matched captured roster/parity bytes. Build argv is not independently recoverable from the stage, so the ELF's compiler identity, source identities, and observed build log are not an independent reproducible-build attestation.
- Runner SHA-256 `85674fd4183eb2bf9b3456f4cb4e89bf6f18db2f8420f920ac02bd60ece62ae1`; plan SHA-256 `b101192246e43d02f5d1437a70ecd51c3942b903f7eefd5de00c9ae9365e7ffe`; clock receipt SHA-256 `84434ea80b649404e43d81b73a549266bea51eaa90c94f4c177739f12f1ad51b`. Positive preflight child CPU delta 96,408,099 ns; child and observer pinned separately.
- Raw 1,767,440 B, SHA-256 `d2b4d5c4cbf9c547036780190d0dd2b7c03684fe86c957512c39fceff7b9f021`; completion SHA-256 `24f3979ca2c5afa696d6a7b27f456c4ad640038e9484747b9df442f3ed2d6942`.

## Hypothesis, method, and limitations
A table remains painted behind an active panel; the original implementation constructs a full flattened selection String and stores text-layout hits even though the panel suppresses the selection listener. The candidate keeps identical byte offsets and selection ranges while skipping flattened String ownership and hit-vector insertion under that condition. The isolated witness models only the actual A String operations and B enum helper, with prebuilt identical cell inputs. It explicitly black-boxes A's materialization before covered-path drop. No GPUI TextLayout, shaping, drawing, hit vector, native UI/device or application measurements are included. The individual inline_text layout clone was not eliminated by V1. The source-only candidate cannot establish whether the real panel induces frequent table repaints or whether native machine code has identical overhead.

There are 13 shapes × covered/open × plain/selected =52 cases, each with nine rotating AAB/ABA/BAA triplets, i.e. **1,404 complete system records**. All raw identities, checksums, line formats, plan order, child clocks, exit statuses, empty stderr, and group cleanup were independently verified. For each triplet compare B with arithmetic mean of its two A observations; report median paired ratio minus one. Table CPU A→B is median absolute nanoseconds per projection for each side, distinct from paired ratio; wall Δ uses the same paired estimator. CPU wins = groups where B < mean A; adverse = groups where B >1.05× mean A. A/A spread = median absolute A1−A2 divided by mean A. Negative Δ is improvement.

Each record contains process-memory samples before go, after timed work, after output retirement, and after input release: **5,616 PSS snapshots**, all observable. The table reports median within-process Pss_Anon delta from before to timed/retired/released (KiB), not total app PSS or peak between sampling boundaries. String capacity is backing capacity (bytes), not allocator-request count or physical RAM. Covered A already drops its flattened String before TIMED; residual anon pages can persist within the allocator, not a live retained object/leak. Open A/B hold the final capture until RETIRED. Selected cases build a reference in preparation outside measured interval, so within-process baseline may differ from plain cases. Comparisons are within each case, not cross-selected/plain.

## Complete scenario aggregates
| Case | CPU median ns A→B | Paired CPU Δ | Wall Δ | CPU wins/9 | >5% adverse/9 | A/A spread | String capacity (bytes) A→B | Anon Δ timed KiB A→B | Retired KiB A→B | Released KiB A→B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| zero/covered/plain | 19.3→20.6 | +5.8% | +6.7% | 2 | 5 | 7.6% | 0→0 | 0→0 | 0→0 | 0→0 |
| zero/covered/selected | 18.9→21.2 | +12.1% | +12.0% | 1 | 5 | 6.0% | 0→0 | 0→0 | 0→0 | 0→0 |
| zero/open/plain | 28.5→29.1 | +5.5% | +5.7% | 4 | 5 | 3.6% | 0→0 | 0→0 | 0→0 | 0→0 |
| zero/open/selected | 28.3→28.8 | +0.6% | +2.7% | 4 | 1 | 4.4% | 0→0 | 0→0 | 0→0 | 0→0 |
| empty-row/covered/plain | 21.0→20.5 | -0.3% | -0.2% | 5 | 4 | 6.9% | 0→0 | 4→4 | 4→4 | 4→4 |
| empty-row/covered/selected | 20.4→22.2 | +5.0% | +4.6% | 2 | 5 | 2.9% | 0→0 | 0→0 | 0→0 | 0→0 |
| empty-row/open/plain | 27.6→28.3 | +1.1% | +1.0% | 4 | 3 | 5.1% | 0→0 | 0→0 | 0→0 | 0→0 |
| empty-row/open/selected | 28.2→28.4 | +2.8% | +2.4% | 4 | 2 | 6.8% | 0→0 | 0→0 | 0→0 | 0→0 |
| empty-cell/covered/plain | 24.6→24.0 | -4.1% | -3.8% | 6 | 3 | 9.9% | 0→0 | 0→0 | 0→0 | 0→0 |
| empty-cell/covered/selected | 25.1→23.8 | -6.2% | -6.1% | 7 | 2 | 5.0% | 0→0 | 0→0 | 0→0 | 0→0 |
| empty-cell/open/plain | 28.1→32.3 | +15.6% | +15.9% | 1 | 7 | 3.6% | 0→0 | 0→0 | 0→0 | 0→0 |
| empty-cell/open/selected | 28.2→31.0 | +10.0% | +7.0% | 1 | 7 | 10.8% | 0→0 | 0→0 | 0→0 | 0→0 |
| one-short/covered/plain | 42.5→22.8 | -45.7% | -46.0% | 9 | 0 | 2.9% | 8→0 | 0→0 | 0→0 | 0→0 |
| one-short/covered/selected | 45.5→24.5 | -46.0% | -46.4% | 9 | 0 | 1.2% | 8→0 | 0→0 | 0→0 | 0→0 |
| one-short/open/plain | 45.1→43.2 | +0.3% | +0.7% | 4 | 1 | 9.5% | 8→8 | 0→0 | 0→0 | 0→0 |
| one-short/open/selected | 45.0→46.5 | +1.6% | +1.6% | 3 | 2 | 5.4% | 8→8 | 0→0 | 0→0 | 0→0 |
| ordinary-2x3/covered/plain | 218.6→48.2 | -78.0% | -78.7% | 9 | 0 | 6.3% | 128→0 | 0→0 | 0→0 | 0→0 |
| ordinary-2x3/covered/selected | 231.3→54.8 | -76.0% | -76.4% | 9 | 0 | 5.5% | 128→0 | 0→0 | 0→0 | 0→0 |
| ordinary-2x3/open/plain | 228.3→254.2 | +12.5% | +12.0% | 0 | 8 | 4.8% | 128→128 | 0→0 | 0→0 | 0→0 |
| ordinary-2x3/open/selected | 233.1→263.7 | +14.9% | +15.1% | 0 | 9 | 4.6% | 128→128 | 0→0 | 0→0 | 0→0 |
| ordinary-8x4/covered/plain | 374.5→199.5 | -49.1% | -49.5% | 9 | 0 | 7.0% | 1536→0 | 4→0 | 4→0 | 4→0 |
| ordinary-8x4/covered/selected | 491.8→206.2 | -58.5% | -59.1% | 9 | 0 | 4.0% | 1536→0 | 0→0 | 0→0 | 0→0 |
| ordinary-8x4/open/plain | 375.4→616.7 | +57.8% | +57.7% | 0 | 9 | 8.1% | 1536→1536 | 4→4 | 4→4 | 4→4 |
| ordinary-8x4/open/selected | 500.4→782.6 | +59.8% | +60.2% | 0 | 9 | 4.4% | 1536→1536 | 0→0 | 0→0 | 0→0 |
| ragged-utf8/covered/plain | 122.3→55.9 | -53.8% | -54.4% | 9 | 0 | 3.2% | 32→0 | 0→0 | 0→0 | 0→0 |
| ragged-utf8/covered/selected | 129.9→65.7 | -49.5% | -50.1% | 9 | 0 | 7.1% | 32→0 | 0→0 | 0→0 | 0→0 |
| ragged-utf8/open/plain | 122.6→166.1 | +32.6% | +32.7% | 0 | 9 | 6.9% | 32→32 | 0→0 | 0→0 | 0→0 |
| ragged-utf8/open/selected | 130.5→181.6 | +31.1% | +31.5% | 0 | 9 | 4.2% | 32→32 | 0→0 | 0→0 | 0→0 |
| small-32x5/covered/plain | 1219.7→809.5 | -33.6% | -33.8% | 9 | 0 | 5.0% | 16384→0 | 16→0 | 16→0 | 16→0 |
| small-32x5/covered/selected | 1334.2→954.8 | -29.1% | -29.4% | 9 | 0 | 3.3% | 16384→0 | 4→0 | 4→0 | 4→0 |
| small-32x5/open/plain | 1163.4→1971.8 | +69.2% | +70.4% | 0 | 9 | 3.4% | 16384→16384 | 16→16 | 16→16 | 16→16 |
| small-32x5/open/selected | 1398.2→2251.8 | +50.8% | +51.7% | 2 | 7 | 6.7% | 16384→16384 | 4→4 | 4→4 | 4→4 |
| 100x5/covered/plain | 3651.1→2561.9 | -30.1% | -30.2% | 8 | 1 | 7.7% | 32768→0 | 32→0 | 32→0 | 32→0 |
| 100x5/covered/selected | 3876.6→2903.9 | -25.3% | -25.3% | 9 | 0 | 10.5% | 32768→0 | 0→0 | 0→0 | 0→0 |
| 100x5/open/plain | 3658.9→5948.3 | +54.9% | +55.0% | 0 | 9 | 4.8% | 32768→32768 | 32→32 | 32→32 | 32→32 |
| 100x5/open/selected | 4006.9→6661.7 | +59.4% | +60.2% | 0 | 9 | 12.3% | 32768→32768 | 0→0 | 0→0 | 0→0 |
| 1000x5/covered/plain | 38694.4→26557.6 | -34.2% | -34.3% | 9 | 0 | 9.2% | 524288→0 | 328→0 | 328→0 | 328→0 |
| 1000x5/covered/selected | 38700.6→30509.1 | -20.3% | -20.7% | 8 | 1 | 6.1% | 524288→0 | 196→0 | 196→0 | 196→0 |
| 1000x5/open/plain | 37383.9→58566.3 | +60.3% | +61.0% | 0 | 9 | 6.1% | 524288→524288 | 328→328 | 328→328 | 328→328 |
| 1000x5/open/selected | 39978.2→63454.3 | +57.1% | +57.5% | 0 | 9 | 8.0% | 524288→524288 | 196→196 | 196→196 | 196→196 |
| wide-5x128/covered/plain | 4216.4→3152.3 | -25.6% | -27.6% | 9 | 0 | 7.8% | 32768→0 | 24→0 | 24→0 | 24→0 |
| wide-5x128/covered/selected | 4863.8→3669.9 | -24.8% | -24.8% | 9 | 0 | 10.7% | 32768→0 | 0→0 | 0→0 | 0→0 |
| wide-5x128/open/plain | 4093.5→7000.2 | +68.3% | +71.7% | 0 | 9 | 4.1% | 32768→32768 | 24→24 | 24→24 | 24→24 |
| wide-5x128/open/selected | 4747.9→7555.2 | +60.9% | +61.8% | 0 | 9 | 4.2% | 32768→32768 | 0→0 | 0→0 | 0→0 |
| long-cell-10x10/covered/plain | 1598.6→538.4 | -68.4% | -69.1% | 9 | 0 | 12.3% | 32768→0 | 28→0 | 28→0 | 28→0 |
| long-cell-10x10/covered/selected | 1609.6→606.1 | -62.9% | -63.3% | 9 | 0 | 6.9% | 32768→0 | 0→0 | 0→0 | 0→0 |
| long-cell-10x10/open/plain | 1580.4→1651.3 | +5.9% | +5.4% | 2 | 5 | 3.6% | 32768→32768 | 32→32 | 32→32 | 32→32 |
| long-cell-10x10/open/selected | 1750.6→1822.9 | +0.8% | +3.1% | 3 | 4 | 10.4% | 32768→32768 | 0→0 | 0→0 | 0→0 |
| synthetic-16x4-4096/covered/plain | 7630.8→455.1 | -93.8% | -95.6% | 9 | 0 | 5.3% | 524288→0 | 264→0 | 264→0 | 264→0 |
| synthetic-16x4-4096/covered/selected | 7584.4→502.7 | -93.4% | -94.5% | 9 | 0 | 7.0% | 524288→0 | 144→0 | 144→0 | 144→0 |
| synthetic-16x4-4096/open/plain | 7478.4→7420.3 | -1.4% | -1.2% | 6 | 1 | 4.5% | 524288→524288 | 264→264 | 264→264 | 264→264 |
| synthetic-16x4-4096/open/selected | 7261.1→8229.7 | +5.3% | +5.3% | 2 | 5 | 4.0% | 524288→524288 | 144→144 | 144→144 | 144→144 |

## Decision: HOLD
The covered-table target is real in this isolated phase. For 1,000×5 64-byte cells, 324,999 bytes of flattening disappear and String capacity falls from 524,288 bytes to zero; paired CPU −34.2% plain (9/9 wins), −20.3% selected (8/9 wins); anonymous-page delta 328→0 KiB plain and 196→0 KiB selected at each post-work sample. This is not a leak or whole-application RAM claim. Small covered 2×3 improves ~78%; long 10×10 cells improve ~68%; the explicitly synthetic 4,096-byte cells give >93% target reduction, without establishing real producer admission/frequency.

Ordinary open paths fail the acceptance gate: 2×3 +12.5%/+14.9% per plain/selected; 8×4 +57.8%/+59.8%, 100×5 +54.9%/+59.4%, 1,000×5 +60.3%/+57.1%, wide +68.3%/+60.9%, all nine CPU groups >5% adverse in those latter categories. Ragged UTF-8 +32.6%/+31.1% with all nine adverse; 32×5 plain +69.2% all nine adverse. Memory/capacity is identical in these open controls, without compensating benefit. Do not promote or count V1.

**Unmeasured conceptual direction only:** hoist the panel decision outside the outer/inner cell loops so ordinary capture keeps its existing specialized String path, and use a count-only path when the panel suppresses selection. Any future design needs fresh source review, exact parity, ordinary-control measurements, and real Android render verification. No such alternative was implemented, tuned or measured here. No Git/product changes or new execution for this report.

