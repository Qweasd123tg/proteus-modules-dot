# GPUI dispatch hit-test expensive traversal witness V2.1 — strict HOLD

## Exact scope

Desktop current 0e287c7d1f86ed5dc3e2bbc0a8591366e3b66ea6; direct d8be→0e only repositories.json Core pin, product GPUI sources and Cargo.lock unchanged. Candidate 8feef32d0151d01c3495c64fd2a4297ae83a041510ba1ee6fb156854e7d889b8, 21,091 B, patch-id79a46ead779dceed21f0300ca7e639cadc864d99, 13 strict clean forward/reverse hunks. Fixture abdfe8be3f9c539936db01779a44a8fb3e0435801af12e8df675e57fee8ed8e6 (45,535 B). V2.1 corrects only source materialization's two shadowing loop variables and fresh sibling/script hashes; V2.0 exact partial 19-file failed stage retained, no product/fixture/pin changes. Actual materialization receipt 2a431898e63cb4db044c4e5f08c0f018454cb4801a9657032970a5a5ff07f5d2 exactly predicted (6,649 B). Exact fresh release ELF faa43766f28ce2a09a932a6ab278e66dcd47a78904728a6dd52167818dc259ae (494,984 B), build receipt 564b6bba676dbb7dfde8e8ce4b2cc9ef444f3020285f31cbee4387f514f02c86, lock 8658ec1f35a8c0482d1bab44038c7482b485c99751e5197d99d002f65c8ebbd3. Serial actual Rust1.100.1 release opt-level=s ThinLTO 1 CGU, 30 authentic pinned archives, metadata22/effective tree20/actual compiled identities18 incl root, all 40 artifact files hash verified. Six build/diagnostic supervision records exit0, no live/inspection/kill errors. Compiler diagnostics symbols.txt SHA8d3f37afea6e874a5f72f9df6e3f73cab131019fa456164a28a80e368986bb61 101,595 B; disassembly.txt SHA f02cbd7f7877f6e9bb956df345e7ceb5297a69a8b44b2064172190a7b631ac5c 5,077,248 B.

Candidate marks a same-point hit result reusable only after the actual raw flat traversal visited ≥256 boxes, including a terminating blocker, not just total stored boxes. Native composition never certified. Existing frame/popup/capture/listener lifecycle proof retained; source native tests not run. The immutable fixture before module and 29 old case rows/repeats exactly preserved, nine added depth/partial-block/native/outside controls. Actual A sample0x23f73→step0x229c8, B sample0x23b66→step0x22802. Old raw0x23dc7 vs ignored-count raw0x1fd6d: 78 initial/hot-loop instructions through offset0x138 identical opcodes/offsets modulo relative calls to the same geometry/reserve symbols; visited calculation eliminated, result-copy epilogue differs. B certified raw0x1ff49 distinct: actual reverse-iter byte-offset bookkeeping plus final shift/multiply/sub/compare256, exact visited witness. Source did not add a per-row explicit counter, compiler does maintain an additional byte offset. Actual B step evaluates finite coordinates before expensive bool even on cheap/native misses (0x2295d–0x2297c), and calls a separate composition helper with an intermediate result copy versus baseline's inlined pointer helper. This is diagnostic compiler output, not hand assembly. Causation for observed losses is a hypothesis, not individually measured attribution.

Actual completed phase receipt e6d58c8d0c5199044bc829db0fb69c396d874a919ad0106c4862413a76838c99 (38,033 B), CPU5. Resource minima workspace15,731,589,120 B, tmp5,225,631,744 B, effective memory9,579,745,280 B. All 78 exact raw log/stderr SHA/size identities, 39/39 supervised process outcomes and all 1026 timing records independently validated. 38 parity cases ×72 exact event snapshots = 2,736, actual hit result and certificate oracle pass. 38 separate case processes ×27 intra-process timing samples in nine balanced rotated A0/B/A1 triples, one fresh parity process =39 total; not 1026 fresh processes. Layout [Pixels, Point, Bounds, Hitbox, HitTest, WindowShell] A=[4,8,16,48,80,224] B=[4,8,16,48,80,232] B. No allocator/PSS, real GPUI event listeners, real layout/renderer/native/GPU/Wayland/device/FPS measures.

## Decision

**HOLD, not accepted or counted.** The prior V1.3 adverse top-block8193-moved and outside256 gates are repaired in this reduced phase: 50.71→42.16 ns/event, paired CPU ratio .8243 (8/9 faster, 1/9 above both A), and 16.87→4.48 ns, .2691 (9/9 faster). New depth255/256/257 controls prove admission is based on actual visits; all added depth and outside controls improve measured phase. For 8,193 raw boxes with actual long traversal, burst 30.888→1.634 µs/event, paired .0507, warm 30.611 µs→16.66 ns (.0005), 1,024 burst 3.856→.202 µs (.0510), mixed .3165; all 9 target pairs faster. Real incidence/frequency, listener work and application frame time unmeasured.

Strict cheap/native ordinary regressions are stable and decisive: empty17.29→18.90 ns, ratio1.1004, 0/9 faster, 8 above both A (median A/A spread2.3%); native256-warm40.13→53.11 ns, ratio1.2911, 0/9 faster/9 above both, A/A2.2%; native1024-moved95.25→108.28 ns, ratio1.1427, 0/9 faster/9 above both A, A/A3.4%; native8193-burst41.92→52.67 ns, ratio1.2969, 0/9 faster/8 above both A, A/A8.0%. Wall corroborates all four. Native controls are actual reduced composition source, not real platform surfaces/device. No full app degradation or FPS claim. No exclusion of valid native/empty workload, no posthoc ordinary gate relaxation.

## All 38 measured groups

Median paired baseline mean(A0,A1) and median B ns/event, median of nine paired B/mean(A0,A1), B faster/above both counts, median symmetric A/A spread max/min−1. Ratio <1 better. Median ratios may differ from ratios of medians. Rounded display; exact raw unchanged.

| Case | CPU A→B ns | CPU ratio | CPU faster / above both | CPU A/A | Wall A→B ns | Wall ratio | Wall faster / above both | Wall A/A |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ordinary-empty | 17.29→18.90 | 1.1004 | 0/9 / 8/9 | 2.3% | 17.29→18.90 | 1.1008 | 1/9 / 7/9 | 4.7% |
| ordinary-one-moved | 45.97→39.78 | 0.8743 | 9/9 / 0/9 | 3.9% | 46.00→39.77 | 0.8743 | 9/9 / 0/9 | 3.9% |
| ordinary-eight-burst | 70.39→59.75 | 0.8435 | 9/9 / 0/9 | 3.3% | 70.72→59.74 | 0.8434 | 9/9 / 0/9 | 3.4% |
| ordinary32-warm | 165.10→156.84 | 0.9295 | 9/9 / 0/9 | 3.0% | 165.10→156.84 | 0.9303 | 9/9 / 0/9 | 3.0% |
| ordinary32-moved | 176.42→165.63 | 0.9189 | 9/9 / 0/9 | 5.4% | 176.69→165.62 | 0.9189 | 9/9 / 0/9 | 5.4% |
| threshold255-burst | 986.82→976.80 | 0.9830 | 5/9 / 2/9 | 3.0% | 986.80→979.87 | 0.9860 | 5/9 / 2/9 | 3.0% |
| threshold256-burst | 979.24→56.17 | 0.0561 | 9/9 / 0/9 | 3.8% | 979.40→56.14 | 0.0562 | 9/9 / 0/9 | 3.9% |
| threshold256-moved | 1005.52→931.91 | 0.9334 | 8/9 / 1/9 | 3.6% | 1005.51→933.04 | 0.9333 | 8/9 / 1/9 | 3.6% |
| catalog1024-burst | 3856.34→201.76 | 0.0510 | 9/9 / 0/9 | 3.4% | 3856.97→202.01 | 0.0509 | 9/9 / 0/9 | 3.4% |
| catalog8193-burst | 30887.97→1634.20 | 0.0507 | 9/9 / 0/9 | 3.1% | 30892.76→1643.51 | 0.0511 | 9/9 / 0/9 | 3.1% |
| catalog8193-warm | 30610.57→16.66 | 0.0005 | 9/9 / 0/9 | 2.2% | 30693.75→14.16 | 0.0005 | 9/9 / 0/9 | 2.6% |
| catalog8193-moved | 34473.06→32360.21 | 0.9286 | 6/9 / 2/9 | 10.7% | 34470.57→33235.11 | 0.9260 | 6/9 / 2/9 | 10.7% |
| catalog8193-frame-churn | 45301.98→43531.55 | 0.9780 | 7/9 / 2/9 | 10.6% | 45299.72→43530.36 | 0.9780 | 7/9 / 2/9 | 10.0% |
| catalog8193-mixed | 31486.93→10243.40 | 0.3165 | 9/9 / 0/9 | 3.9% | 31482.83→10242.02 | 0.3165 | 9/9 / 0/9 | 3.9% |
| clip8193-burst | 32834.09→1629.95 | 0.0500 | 9/9 / 0/9 | 5.9% | 33021.77→1627.16 | 0.0499 | 9/9 / 0/9 | 8.3% |
| top-block1024-warm | 50.05→41.51 | 0.8287 | 8/9 / 1/9 | 4.4% | 50.05→41.51 | 0.8286 | 8/9 / 1/9 | 4.4% |
| top-block1024-moved | 50.91→41.55 | 0.8160 | 9/9 / 0/9 | 2.5% | 50.90→41.55 | 0.8158 | 9/9 / 0/9 | 2.5% |
| top-block8193-warm | 49.70→42.71 | 0.8335 | 8/9 / 1/9 | 4.7% | 49.69→42.70 | 0.8336 | 8/9 / 1/9 | 4.7% |
| top-block8193-moved | 50.71→42.16 | 0.8243 | 8/9 / 1/9 | 4.6% | 50.71→42.15 | 0.8242 | 8/9 / 1/9 | 4.6% |
| scroll-block256-burst | 1129.15→635.97 | 0.5393 | 9/9 / 0/9 | 6.5% | 1167.28→635.91 | 0.5393 | 9/9 / 0/9 | 6.5% |
| spill1024-warm | 21586.64→5.33 | 0.0002 | 9/9 / 0/9 | 3.1% | 21587.84→5.29 | 0.0002 | 9/9 / 0/9 | 3.1% |
| spill1024-moved | 15115.86→12951.34 | 0.8638 | 9/9 / 0/9 | 3.2% | 15115.93→12953.05 | 0.8638 | 9/9 / 0/9 | 3.2% |
| outside256 | 16.87→4.48 | 0.2691 | 9/9 / 0/9 | 7.3% | 16.87→4.48 | 0.2690 | 9/9 / 0/9 | 7.3% |
| exit-reentry1024 | 2645.71→1259.75 | 0.4761 | 9/9 / 0/9 | 3.8% | 2645.53→1259.63 | 0.4761 | 9/9 / 0/9 | 3.8% |
| nonfinite1024 | 3854.49→3657.46 | 0.9296 | 8/9 / 0/9 | 2.3% | 3856.28→3661.66 | 0.9297 | 8/9 / 1/9 | 2.4% |
| native256-warm | 40.13→53.11 | 1.2911 | 0/9 / 9/9 | 2.2% | 40.12→53.10 | 1.2914 | 0/9 / 9/9 | 2.1% |
| native1024-moved | 95.25→108.28 | 1.1427 | 0/9 / 9/9 | 3.4% | 95.25→108.36 | 1.1438 | 0/9 / 9/9 | 3.4% |
| fractional32-edge | 167.78→158.64 | 0.9530 | 9/9 / 0/9 | 2.8% | 167.77→158.65 | 0.9530 | 9/9 / 0/9 | 2.7% |
| fractional1024-edge | 3854.53→1821.91 | 0.4627 | 9/9 / 0/9 | 3.4% | 3854.24→1821.80 | 0.4601 | 9/9 / 0/9 | 6.2% |
| depth255-8193-warm | 1024.43→955.98 | 0.8980 | 8/9 / 0/9 | 5.3% | 1024.03→955.57 | 0.8971 | 8/9 / 0/9 | 5.5% |
| depth255-8193-moved | 987.67→940.15 | 0.9457 | 8/9 / 0/9 | 2.9% | 987.61→940.12 | 0.9453 | 8/9 / 0/9 | 2.9% |
| depth256-8193-warm | 1000.99→3.58 | 0.0036 | 9/9 / 0/9 | 3.4% | 1000.79→3.53 | 0.0035 | 9/9 / 0/9 | 3.4% |
| depth256-8193-moved | 998.96→936.37 | 0.9052 | 7/9 / 2/9 | 4.3% | 998.66→935.94 | 0.9051 | 7/9 / 2/9 | 3.8% |
| depth257-8193-burst | 1012.22→55.48 | 0.0549 | 9/9 / 0/9 | 6.2% | 1011.98→55.18 | 0.0547 | 9/9 / 0/9 | 6.2% |
| partial-top8193-mixed | 15526.52→5202.38 | 0.3340 | 9/9 / 0/9 | 7.1% | 15524.97→5200.44 | 0.3340 | 9/9 / 0/9 | 7.0% |
| native8193-burst | 41.92→52.67 | 1.2969 | 0/9 / 8/9 | 8.0% | 41.92→52.81 | 1.3004 | 0/9 / 8/9 | 8.0% |
| outside0 | 16.49→4.90 | 0.3014 | 9/9 / 0/9 | 2.9% | 16.49→4.89 | 0.3011 | 9/9 / 0/9 | 2.9% |
| outside8193 | 18.25→5.39 | 0.2675 | 9/9 / 0/9 | 5.8% | 18.24→5.38 | 0.2674 | 9/9 / 0/9 | 5.8% |

## Reproduction / next gate

Keep both V1.3 and V2.1 negative evidence, failed partial V2.0 source and actual fresh V2.1 receipt. Relative evidence layout: candidate.patch, main.rs, Cargo.toml, pins.json, materialization.json, phase_supervision.py, materialize.py, phase.py, run.py, resolver-evidence.json, compile-evidence.json, v2-evidence.json; authentic production lock inputs, fresh guarded offline lock and toolchain; build-receipt.json, vendor-manifest.json, symbols.txt/disassembly.txt SHA proof; raw/parity.log and raw/case-*.log plus all .stderr, phase receipt and derived summary. If normalizing host absolute argv or paths for publication, preserve original hashes and label derivative. No raw fixture user data. Native three actual GPUI tests and current real GPU/renderer/device remain separate gate.

Only consider a new source design if native composition and empty raw routes can bypass candidate dispatch entirely using existing finalized frame authority, without a new broad check or coupling. No V2.1 retuning or accepted count.
