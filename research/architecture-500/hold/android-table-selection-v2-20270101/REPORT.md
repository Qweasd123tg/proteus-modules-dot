# Android covered-table selection V2: measured HOLD
**Independent from V1; not accepted.** Source-level parity and isolated host CPU/memory phase complete, ordinary controls unresolved; native Android UI/build/performance gate remains HOLD.

## Immutable evidence
- Android baseline commit `5abc0eed3b85dd504965d51273768bc313cac695`, product path `gpui-lab/src/ui/transcript/rich.rs`.
- Original product blob `1feb31103111032dd1875b65e1f3ecf994f2b2e8`, V2 candidate blob `2d82213e5e25dc332cffda29c85df9e7cfcef58f`; patch SHA-256 `bde18bc2523207bb869362d5ec16603c658c562be5656ee73a45c3bb02e24dd0`. Exact forward/reverse source application checked independently. V2 is based on original A, not on V1.
- Projection-test source SHA-256 `b740801d8ae0b002344791fd5d6aaff398deed63a29d6030c86dd4122d875af2`; fixture source SHA-256 `8c126dffe870d2e3e6fca537c75259c90ca1516a8e612c1619efad0b4dd1a799`; fixture source manifest SHA-256 `bca595cc4ea9ad0d499e702a5077fd90b6df50303942d096f623f0d15ab11df5`.
- Actual projection-test ELF 7,200,344 B, SHA-256 `09dcf5de445e68b77912f4fba43996353de481e845d6741489f1a5cba8156c7c`; phase fixture ELF 4,539,952 B, SHA-256 `ecb75909477219061d29eaf64c09e03588c20aedd64a9202cf5698aa403c711d`; build-argv SHA-256 `7a3039a0b23434f7408e2d6a34e2a84f7a99e03096b7030394e52199c659d2c3`. ELF identifies Rust 1.100.1 (20ddd0171) and LLD 23.1.5; optimized phase uses opt-level=s, panic=abort, codegen-units=16.
- Projection test stdout SHA-256 `3d85e7484151a8aa2977bcde27154410bc544f8fe9b17d7ffa516ef8f0bbc885` (1/1 test, 1,150 selection scenarios, 6,318 cell comparisons). Fresh roster SHA-256 `ff2ddca9a7328ee93d432b6407fde0c3866cd122d879bbf23952aa54123b7b96`; fresh parity SHA-256 `65a09c98c8bcf405bbe92e071802b76d764a9db8132eeebaf2df3058f9a201d0`. All 52 scenarios and 26,044 cell traces passed; independent regeneration from V2's source matched actual roster/parity bytes. Equal hashes to V1 for these two text outputs are expected from equivalent fixtures, not receipt or timing reuse.
- Runner SHA-256 `cdbe3eaa2aebaed53e92a4f5b16de19b5a80b1a4a4b4ac31466f982b58c4d09f`; plan SHA-256 `b350bc398484cbc86080fc5a69262d7f9878b816603d0d12d0f1f872a8692539`; clock receipt SHA-256 `216652849c25c32f675d063fed6b226aefe5b79ad77a44206e7526d3137272b6`; true child-CPU clock preflight delta 134,661,054 ns.
- Raw 1,767,386 B, SHA-256 `2f8040586f38acbca0a391b48ca68d9e8d256da73ac8a5c1ca1fb578e42762e8`; COMPLETE SHA-256 `f50b9d722f5378ba08301b85e35bb80cfe64911ffa7f3ca22fa4d3adf85c6e8f`.

## Hypothesis and machine-code check
The original always prepares flattened selection text and builds a hit collection even when an open panel prevents selection interactions. V2 branches once per rendered table, specializing one shared source projection loop using const CAPTURE true/false, keeping the ordinary String push(char), len, push_str operations and original selected-range clipping. When covered, the candidate counts bytes and drops individual returned hit layouts rather than storing them; it does not change rendering or selection highlights. The original selection helper already returns the grid when a panel is present. V2 retains the common outer wrapper and cell rendering, and does **not** eliminate individual inline_text TextLayout clones.

Actual phase machine-code sizes: timed A 862 B, B capture=true 779 B, B capture=false 502 B; B sum 1,281 B (+419 B, +48.6% vs single A symbol), true alone −83 B. The ordinary loop's inspected mnemonic sequence has 121 instructions versus A's 122 (one A mov removed), same reserve and memcpy destinations; addresses/register allocation differ. No per-cell enum/extra helper calls were observed. Count loop has zero calls and no reserve/memcpy; two empty cleanup calls remain after the loop (no allocation/copy in the count loop). This is host fixture codegen, not a claim of native GPUI codegen. Mixed V2 ELF .text 265,491 B is not a product size comparison: the product's two T monomorphizations may become four body specializations. Actual separately linked same-ABI product .text, stripped library and APK size must be measured.

## Measurement and limitations
A original and B const-specialized isolated String/offset projection, 13 shapes × covered/open × plain/selected =52 scenarios. Nine balanced AAB/ABA/BAA triplets per case; **1,404 complete system records**, no V1 timing reuse. All identities, complete roster/order, protocol, checksums, materialized bytes/capacity/retained conditions, positive process clocks, exit status, zero stderr, and clean process groups independently verified. CPU and wall paired change = median of nine B / mean(A1,A2) ratios −1. Absolute CPU nanoseconds per projection are separate side medians. CPU wins counts ratio<1; adverse counts ratio>1.05. A/A spread = median absolute difference between its two A observations divided by their mean. Negative change is faster.

**5,616 process memory snapshots**, all observable: before/timed/retired/released for every record. Table uses within-process Pss_Anon delta relative to before in KiB, medians across each side, not total product PSS or unobserved peak. Capacity is String backing allocation size, not allocator request count, native process RSS, or leaked memory. Covered A drops its selection String before TIMED; residual anonymous allocator pages can remain after drop. Selected preparation runs outside the timed interval and can affect baseline; compare within each case only. This witness deliberately black-boxes A's source materialization before dropping it. No GPUI TextLayout, hit-vector allocation, glyph shaping, renderer, native UI, actual panel repaint frequency or full application memory/FPS measured.

## Complete scenario aggregates
| Case | CPU median ns A→B | Paired CPU Δ | Wall Δ | CPU wins/9 | >5% adverse/9 | A/A spread | String capacity (bytes) A→B | Anon Δ timed KiB A→B | Retired KiB A→B | Released KiB A→B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| zero/covered/plain | 30.2→12.6 | -60.2% | -65.7% | 7 | 2 | 33.6% | 0→0 | 0→0 | 0→0 | 0→0 |
| zero/covered/selected | 20.8→9.8 | -51.6% | -52.5% | 8 | 1 | 10.0% | 0→0 | 0→0 | 0→0 | 0→0 |
| zero/open/plain | 31.2→30.3 | -3.4% | -2.6% | 6 | 2 | 15.0% | 0→0 | 0→0 | 0→0 | 0→0 |
| zero/open/selected | 29.7→32.0 | +7.4% | +7.3% | 1 | 6 | 7.9% | 0→0 | 0→0 | 0→0 | 0→0 |
| empty-row/covered/plain | 22.5→11.4 | -48.5% | -48.1% | 9 | 0 | 13.4% | 0→0 | 4→4 | 4→4 | 4→4 |
| empty-row/covered/selected | 22.2→10.4 | -52.1% | -53.0% | 9 | 0 | 12.3% | 0→0 | 0→0 | 0→0 | 0→0 |
| empty-row/open/plain | 30.2→28.9 | -3.1% | -0.6% | 7 | 2 | 4.0% | 0→0 | 0→0 | 0→0 | 0→0 |
| empty-row/open/selected | 33.8→36.9 | -4.2% | -4.7% | 5 | 4 | 33.6% | 0→0 | 0→0 | 0→0 | 0→0 |
| empty-cell/covered/plain | 27.6→11.7 | -56.1% | -56.6% | 9 | 0 | 14.9% | 0→0 | 0→0 | 0→0 | 0→0 |
| empty-cell/covered/selected | 27.9→12.3 | -55.1% | -57.6% | 9 | 0 | 10.7% | 0→0 | 0→0 | 0→0 | 0→0 |
| empty-cell/open/plain | 34.9→33.9 | -3.3% | -3.0% | 5 | 3 | 14.6% | 0→0 | 0→0 | 0→0 | 0→0 |
| empty-cell/open/selected | 32.1→32.4 | -6.5% | -6.7% | 6 | 3 | 11.0% | 0→0 | 0→0 | 0→0 | 0→0 |
| one-short/covered/plain | 44.9→13.0 | -71.5% | -72.4% | 9 | 0 | 7.2% | 8→0 | 0→0 | 0→0 | 0→0 |
| one-short/covered/selected | 48.7→15.1 | -69.6% | -70.2% | 8 | 1 | 6.2% | 8→0 | 0→0 | 0→0 | 0→0 |
| one-short/open/plain | 45.6→50.7 | +16.4% | +16.9% | 2 | 6 | 11.2% | 8→8 | 0→0 | 0→0 | 0→0 |
| one-short/open/selected | 60.6→57.3 | -10.5% | +3.6% | 5 | 3 | 39.5% | 8→8 | 0→0 | 0→0 | 0→0 |
| ordinary-2x3/covered/plain | 287.9→24.9 | -91.8% | -92.4% | 9 | 0 | 28.5% | 128→0 | 0→0 | 0→0 | 0→0 |
| ordinary-2x3/covered/selected | 273.2→39.4 | -89.0% | -89.5% | 9 | 0 | 18.8% | 128→0 | 0→0 | 0→0 | 0→0 |
| ordinary-2x3/open/plain | 253.6→271.1 | -9.5% | -9.5% | 5 | 3 | 13.9% | 128→128 | 0→0 | 0→0 | 0→0 |
| ordinary-2x3/open/selected | 269.0→272.9 | -0.7% | -0.2% | 6 | 2 | 13.6% | 128→128 | 0→0 | 0→0 | 0→0 |
| ordinary-8x4/covered/plain | 475.5→80.5 | -83.7% | -84.4% | 9 | 0 | 10.7% | 1536→0 | 4→0 | 4→0 | 4→0 |
| ordinary-8x4/covered/selected | 611.1→114.4 | -81.5% | -82.0% | 9 | 0 | 11.9% | 1536→0 | 0→0 | 0→0 | 0→0 |
| ordinary-8x4/open/plain | 486.4→464.5 | +0.1% | +0.2% | 4 | 3 | 4.2% | 1536→1536 | 4→4 | 4→4 | 4→4 |
| ordinary-8x4/open/selected | 602.6→609.8 | +0.2% | -1.0% | 4 | 4 | 10.5% | 1536→1536 | 0→0 | 0→0 | 0→0 |
| ragged-utf8/covered/plain | 145.1→27.6 | -81.6% | -82.1% | 9 | 0 | 15.3% | 32→0 | 0→0 | 0→0 | 0→0 |
| ragged-utf8/covered/selected | 161.8→32.9 | -79.8% | -80.4% | 9 | 0 | 12.0% | 32→0 | 0→0 | 0→0 | 0→0 |
| ragged-utf8/open/plain | 156.7→146.7 | -12.0% | -12.2% | 7 | 0 | 12.1% | 32→32 | 0→0 | 0→0 | 0→0 |
| ragged-utf8/open/selected | 163.7→167.2 | +13.9% | +14.1% | 3 | 6 | 23.6% | 32→32 | 0→0 | 0→0 | 0→0 |
| small-32x5/covered/plain | 1625.6→349.7 | -78.4% | -78.9% | 9 | 0 | 10.5% | 16384→0 | 16→0 | 16→0 | 16→0 |
| small-32x5/covered/selected | 1853.7→462.3 | -74.9% | -75.7% | 9 | 0 | 17.6% | 16384→0 | 4→0 | 4→0 | 4→0 |
| small-32x5/open/plain | 2101.9→1885.7 | -9.7% | -9.8% | 7 | 2 | 28.4% | 16384→16384 | 16→16 | 16→16 | 16→16 |
| small-32x5/open/selected | 1858.6→1891.3 | +2.0% | +2.1% | 4 | 3 | 22.4% | 16384→16384 | 4→4 | 4→4 | 4→4 |
| 100x5/covered/plain | 7671.4→1144.1 | -83.1% | -84.3% | 9 | 0 | 35.7% | 32768→0 | 32→0 | 32→0 | 32→0 |
| 100x5/covered/selected | 6876.9→1676.7 | -73.6% | -74.3% | 9 | 0 | 8.8% | 32768→0 | 0→0 | 0→0 | 0→0 |
| 100x5/open/plain | 6857.0→7190.3 | +17.4% | +17.3% | 4 | 5 | 41.4% | 32768→32768 | 32→32 | 32→32 | 32→32 |
| 100x5/open/selected | 5387.2→6363.9 | +12.0% | +11.7% | 4 | 5 | 18.8% | 32768→32768 | 0→0 | 0→0 | 0→0 |
| 1000x5/covered/plain | 55397.8→15022.1 | -73.1% | -73.5% | 9 | 0 | 25.7% | 524288→0 | 328→0 | 328→0 | 328→0 |
| 1000x5/covered/selected | 58998.8→16594.7 | -70.3% | -70.7% | 9 | 0 | 16.9% | 524288→0 | 196→0 | 196→0 | 196→0 |
| 1000x5/open/plain | 59070.2→70321.2 | -1.8% | -1.6% | 5 | 4 | 29.1% | 524288→524288 | 328→328 | 328→328 | 328→328 |
| 1000x5/open/selected | 51037.7→48944.4 | -2.8% | -2.7% | 5 | 4 | 22.7% | 524288→524288 | 196→196 | 196→196 | 196→196 |
| wide-5x128/covered/plain | 7070.0→1388.9 | -79.3% | -80.2% | 9 | 0 | 23.5% | 32768→0 | 24→0 | 24→0 | 24→0 |
| wide-5x128/covered/selected | 7429.9→1950.9 | -76.1% | -76.6% | 9 | 0 | 28.7% | 32768→0 | 0→0 | 0→0 | 0→0 |
| wide-5x128/open/plain | 6316.0→5595.5 | -16.0% | -16.1% | 8 | 1 | 30.2% | 32768→32768 | 24→24 | 24→24 | 24→24 |
| wide-5x128/open/selected | 5852.6→5981.7 | +5.4% | -3.8% | 4 | 5 | 14.6% | 32768→32768 | 0→0 | 0→0 | 0→0 |
| long-cell-10x10/covered/plain | 1795.3→236.2 | -87.3% | -88.7% | 9 | 0 | 6.6% | 32768→0 | 28→0 | 28→0 | 28→0 |
| long-cell-10x10/covered/selected | 1803.8→376.8 | -80.0% | -81.1% | 9 | 0 | 17.1% | 32768→0 | 0→0 | 0→0 | 0→0 |
| long-cell-10x10/open/plain | 1864.5→1758.6 | -0.8% | -1.3% | 5 | 4 | 21.2% | 32768→32768 | 32→32 | 32→32 | 32→32 |
| long-cell-10x10/open/selected | 1959.1→1860.7 | +2.8% | +3.3% | 4 | 4 | 20.9% | 32768→32768 | 0→0 | 0→0 | 0→0 |
| synthetic-16x4-4096/covered/plain | 8426.5→217.3 | -97.5% | -98.4% | 9 | 0 | 8.2% | 524288→0 | 264→0 | 264→0 | 264→0 |
| synthetic-16x4-4096/covered/selected | 10049.1→269.9 | -97.3% | -98.0% | 9 | 0 | 25.0% | 524288→0 | 144→0 | 144→0 | 144→0 |
| synthetic-16x4-4096/open/plain | 10705.6→11293.9 | +39.3% | +39.9% | 4 | 5 | 13.7% | 524288→524288 | 264→264 | 264→264 | 264→264 |
| synthetic-16x4-4096/open/selected | 8348.7→8502.0 | -1.0% | -0.7% | 5 | 3 | 11.9% | 524288→524288 | 144→144 | 144→144 | 144→144 |

## Decision: HOLD, positive target but ordinary evidence not settled
The covered target is substantial: 1,000×5 cells plain CPU 55.40→15.02 µs (paired −73.1%, 9/9 wins), selected 59.00→16.59 µs (−70.3%, 9/9). Wall −73.5%/−70.7%. It removes 324,999 logical flattening bytes, max String capacity 524,288→0 B, and sample-relative anonymous page delta 328→0 KiB plain and 196→0 KiB selected throughout timed/retired/released. This is not a retained live leak or global app RAM claim. Covered 2×3 −91.8%/−89.0%; 8×4 −83.7%/−81.5%; 32×5 −78.4%/−74.9%; 100×5 −83.1%/−73.6%; wide −79.3%/−76.1%; long 10×10 −87.3%/−80.0%; explicitly synthetic 4096-byte cells −97.5%/−97.3% (not proof of actual producer admission).

Unlike rejected V1's severe systematic ordinary regressions, many V2 ordinary controls are near parity: 8×4 +0.1%/+0.2%, 1,000×5 −1.8%/−2.8%, long 10×10 −0.8%/+2.8%. However the predeclared ordinary bound is not established: one-short open/plain +16.4% CPU/+16.9% wall, 6/9 >5% adverse, A/A 11.2%; zero open/selected +7.4%, 6/9 adverse; ragged selected +13.9%, 6/9 adverse, A/A 23.6%; 100×5 +17.4%/+12.0%, 5/9 adverse each, A/A 41.4%/18.8%; wide selected CPU +5.4% with wall −3.8%; synthetic 4096-byte open/plain +39.3%, 5/9 adverse and four CPU wins, A/A 13.7%. Several groups contain large opposing outcomes. These data are noisy and do not establish a causal V2 slowdown, but also do not establish absence of a >5% ordinary regression. Open-path String/PssAnon aggregates are unchanged, without a compensating memory gain. Do not promote or count V2. V1 remains separate measured HOLD.

### Precise next gate (not performed)
1. Independent fresh focused ordinary-control repeat, preserving V2 source and fixture; use pre-registered cases/rotation and identical release settings, no parameter tuning. Resolve the adverse controls above, or preserve HOLD. No repeats are claimed here.
2. Actual separate Android-native builds from unchanged base A and exact V2 B, same pin/ABI, Rust 1.100.1 target std, Forge 0.1.4 and NDK 23.2.8568313. Existing project host test command does not compile Android UI (ui module is target_os=android gated). In separate isolated staged app checkouts run `cd gpui-lab && CARGO_BUILD_JOBS=1 FORGE_JOBS=1 ./native.sh arm64-v8a`; same ABI/locked dependencies, compare actual .text, stripped library and APK size, inspect ordinary and covered body instantiations for both T types. For APK packaging use repo `./apk.sh arm64-v8a` with required Android SDK/API36, BuildTools36.1.0, JDK and pinned ZXing. These dependencies/native target/device were not established on the current measurement host; no native result is claimed.
3. On dedicated Android Vulkan 1.1 device or suitable emulator, same profile and fixture chat: actual panel repaints, unchanged text/selection highlights, long-press and links suppressed while covered and restored on reopening, horizontal scroll and content parity. Compare repeated real frames during panel animation/streaming, PSS/CPU and release after close, plus ordinary no-panel controls. Verify that the covered path is actually exercised at meaningful frequency. Only then decide on production acceptance/binary bloat. No Git/product change, source retuning or new execution performed for this report.

