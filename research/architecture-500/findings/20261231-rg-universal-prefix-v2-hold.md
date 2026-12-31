# rg-search V2 universal-prefix phase result — HOLD, not counted

Source phase passed command/accepted-count parity across all 37 scenarios, but the required wide no-witness low-hit ordinary control materially regresses. Strict decision HOLD, do not publish the product patch, do not run native Cargo, do not threshold-tune. V1 remained source HOLD for changed cache eligibility; V2 fixes cache policy yet still does an O(N) pre-scan on wide no-universal list even if old root planner returned "." on first bare prefix. This is a measured phase failure, not a semantic failure. Source proof: the actual typed tool schema admits the wide input (19,078B arguments; 40,254B ToolCall including raw arguments, below the default 8MiB module frame). The separate native plan was not run, and current target disk/cache cannot certify a full ready exact dependency graph.

## Exact artifacts and scope

Actual latest Modules main1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c GitHub compare identical during planning. Patch af979d7340d450a24f3dfd4c1549e5ed12cc1c32a2a033f020152168ab1d1203, patch-id fe610f035375149dfe8e5e09f85a2d1b3475abb8. Two paths lib.rs 0a44fbac→9be4c0f7 and tests.rs5ddc7ca5→84f9ed80. Source and Cargo.lock unchanged during compile/bench. Source phase main c7c59afa1f59737a729f1b40480f89f5cd4e87d48ca24fe7f59c55a0435ed3b4, old aba46f4171d2ba24cb9f6aaa8ebb95c5a938b980e4860b4484f1cb7929c39778, new 421c6af488fc1feeb8973212af1a36c92f498e5fbcbb5afb4a17933727a80b59, query d517e7d0e9a3816ffe14a4e176dcaaa1ce9ac017c74499abba6893039642ff10.

Exclusive CPU7 build command:
`taskset -c 7 rustc --edition 2024 -O phase/main.rs -o ./phase-bench`
Rustc1.100.1 20ddd0171, exit0, fresh ELF4,657,408B SHA3ba0758a3bf0b2e6a121afdb52c64477c98417ffa54605ed848192a8dae075b5 BuildID b891772d8dc8ab1d420c87eba4fb821515576705; build.log SHA b2ebdc25d5af28effe15511c4b7984b545523927b30463061280a408e2237f09 (only unused use_case/with_use_case fixture warnings). Exclusive phase command `taskset -c 7 ./phase-bench` exit0. Timing log contains 999 lines, 72,273 bytes SHA b62079623b1188bcaffaade6cddabbbaf41b0488e3990869bd27995506cc5628, stderr empty SHA e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855. File creation→last write 86.528s (not independently process elapsed). Exact one process, System allocator, no test counters or cargo/native process. Actual Command program/args/cwd and accepted count checked per case and every synthetic feed accepted. This phase includes actual root filesystem probes plus exact predicate and path-cache closure for supplied path stream, disposal of admitted owned query and emitted Command; excludes JSON and raw rg/subprocess parsing, tool/IPC or whole product. Native raw rg parity tests remained staged, NOT run.

Conditional source operation model: legal 1,000 concrete prefixes + final ./, 1,000 distinct documents, old 1,000 metadata stat probes and 1,001,000 OR comparisons →0. Same exact one rg child command and same suffix predicate; no rg internal file traversal saved. Counts are source/fixture arithmetic, not actual native runtime counters. No memory/whole-call frequency claim.

## Key outcome

- Wide broad-last wall median baseline49.072ms→90.101µs, paired -99.78%, 9/9; CPU48.247ms→124.983µs, paired -99.73%, 9/9 (one candidate CPU-zero sample). Dense suffix wall41.294ms→360.575µs, paired -99.20%, 9/9; CPU40.229ms→373.978µs, -99.19%, 9/9.
- Bare nonuniversal first 'src' returns old root '.' early. With 1000 other prefixes and no matching rows emitted, wall15.691→53.503µs, paired +176.93%, 0/9 wins, absolute median +37.812µs, A/A absolute median32.4%. One emitted row59.983→112.991µs, paired +95.14%, 2/9; 20 rows22.032→56.858µs, +127.71%,1/9. Strong stable zero/20-hit phase regression even allowing noisy A/A. Actual explicit 1000-prefix lists are legal; no measured incidence or end-to-end slowdown estimate.
- Tiny controls mixed, no established material regression there; wide no-broad dense existing old planner similarly noisy. Repeated-path broad-last wall wins, nonbroad/first mixed; cache eligibility exact source-preserved, but CPU timing quantization and larger A/A noise prevent firm secondary ordinary claims.
- CPU schedstat in this environment is coarse/bursty, many short brackets return zero and some CPU values exceed sample wall; zero is NOT zero work. CPU summaries retained diagnostically rather than falsely claiming -100% CPU. Main adverse decision based on wall and exact source pre-scan; broad target large wall effect unambiguous. Nine pairs each: A1, B, A2; B, A1, A2; A1, A2, B; repeat. Baseline each bracket=(A1+A2)/2, A and B columns medians separately, paired delta median of per-bracket signed percentages (may differ from ratio of medians). Wins = B<A count; A/A abs = median abs(100*(A2-A1)/A1). CPU delta/A/A omit zero denominators only, number valid paired brackets displayed, all zero raw samples retained. Wall has no zeros.

## Full wall result (ns per admitted phase query)

| Scenario | Repeats/arm | A median ns | B median ns | Paired delta | Wins/9 | A/A abs | A range ns | B range ns |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| small-empty | 10000 | 1106.1 | 1246.6 | +7.84% | 3 | 6.1% | 919..1924 | 855..1598 |
| small-one | 4000 | 3839.8 | 3937.1 | -2.79% | 5 | 14.2% | 2767..5184 | 2553..4277 |
| small-seven-broad | 1000 | 13799.6 | 13482.3 | -9.08% | 5 | 13.1% | 9852..16761 | 10380..35313 |
| eight-broad | 1000 | 19198.2 | 3015.5 | -86.77% | 9 | 16.6% | 16296..47454 | 1671..5605 |
| wide-no-broad | 32 | 23057359.6 | 20435458.5 | -2.39% | 5 | 17.7% | 17818645..28239197 | 15893201..44578198 |
| wide-broad-first | 64 | 60167.3 | 42817.7 | -30.22% | 9 | 25.2% | 57541..80380 | 27060..58945 |
| wide-broad-last | 32 | 49071709.7 | 90101.2 | -99.78% | 9 | 26.1% | 40931962..66132587 | 46669..274745 |
| wide-broad-last-dense-suffix | 32 | 41293512.2 | 360574.5 | -99.20% | 9 | 19.0% | 35114876..47218646 | 245821..435779 |
| wide-empty-first | 64 | 46565.5 | 27687.9 | -38.64% | 9 | 11.0% | 41596..79536 | 25986..33617 |
| wide-repeat-dot-first | 64 | 54087.6 | 27958.6 | -50.55% | 8 | 6.1% | 45784..83483 | 25676..71248 |
| wide-no-broad-bare-first-hits0 | 256 | 15691.0 | 53502.5 | +176.93% | 0 | 32.4% | 11094..44024 | 31706..96336 |
| wide-no-broad-bare-first-hits1 | 256 | 59982.5 | 112991.1 | +95.14% | 2 | 35.7% | 14335..341196 | 31018..323116 |
| wide-no-broad-bare-first-hits20 | 256 | 22032.2 | 56858.4 | +127.71% | 1 | 16.0% | 11181..112326 | 38975..161482 |
| repeat-1-suffix0-none | 32 | 93181.2 | 93165.4 | -5.52% | 5 | 40.0% | 57856..300780 | 62278..228248 |
| repeat-1-suffix0-first | 128 | 7250.9 | 5337.6 | -39.56% | 5 | 66.0% | 4052..15254 | 3424..36748 |
| repeat-1-suffix0-last | 32 | 153247.8 | 5391.3 | -97.03% | 9 | 49.4% | 104271..318084 | 4503..40627 |
| repeat-1-suffix1-none | 32 | 155843.9 | 180498.9 | +15.82% | 4 | 26.6% | 73141..275791 | 83278..288854 |
| repeat-1-suffix1-first | 128 | 5517.7 | 5851.8 | -21.78% | 6 | 86.7% | 3560..42873 | 3707..40713 |
| repeat-1-suffix1-last | 32 | 132293.7 | 5682.5 | -95.69% | 9 | 43.9% | 62685..175931 | 4789..16411 |
| repeat-1-suffix7-none | 32 | 137747.9 | 138224.8 | -18.94% | 7 | 44.7% | 94597..191840 | 70537..163247 |
| repeat-1-suffix7-first | 128 | 10663.1 | 8625.8 | +8.94% | 4 | 58.8% | 5025..21062 | 4974..18874 |
| repeat-1-suffix7-last | 32 | 96715.7 | 6231.6 | -93.72% | 9 | 18.0% | 56086..176243 | 5808..12578 |
| repeat-1-suffix8-none | 32 | 93671.4 | 111508.7 | -17.92% | 6 | 49.9% | 71242..669734 | 56766..591981 |
| repeat-1-suffix8-first | 128 | 15855.1 | 14694.9 | -40.55% | 6 | 69.3% | 9430..34720 | 4966..32576 |
| repeat-1-suffix8-last | 32 | 188820.7 | 7809.9 | -95.95% | 9 | 29.7% | 88376..236454 | 6010..84951 |
| repeat-2-suffix0-none | 32 | 161564.0 | 155548.3 | +39.69% | 4 | 41.5% | 82405..326108 | 82822..255155 |
| repeat-2-suffix0-first | 128 | 16761.1 | 15428.1 | +6.37% | 4 | 31.8% | 5724..33576 | 5743..37192 |
| repeat-2-suffix0-last | 32 | 340348.7 | 7766.4 | -97.43% | 9 | 60.4% | 138502..640945 | 6934..269193 |
| repeat-2-suffix1-none | 32 | 156575.1 | 205799.6 | +21.31% | 3 | 26.2% | 69829..290114 | 79882..682424 |
| repeat-2-suffix1-first | 128 | 14578.1 | 15285.5 | +6.23% | 4 | 63.0% | 7639..32884 | 6234..22906 |
| repeat-2-suffix1-last | 32 | 103117.7 | 7571.6 | -92.43% | 9 | 40.3% | 77089..161257 | 7001..18463 |
| repeat-2-suffix7-none | 32 | 97965.8 | 74116.4 | -26.38% | 7 | 19.5% | 62450..128231 | 57507..141166 |
| repeat-2-suffix7-first | 128 | 11794.0 | 11627.1 | +20.38% | 4 | 50.7% | 7425..18669 | 7317..35406 |
| repeat-2-suffix7-last | 32 | 102766.4 | 9139.9 | -89.40% | 9 | 35.0% | 80837..133733 | 8072..58168 |
| repeat-2-suffix8-none | 32 | 118769.4 | 110377.5 | +2.03% | 4 | 8.0% | 74734..140719 | 91514..153595 |
| repeat-2-suffix8-first | 128 | 12142.1 | 10243.9 | -13.72% | 5 | 47.4% | 8312..17228 | 8286..18907 |
| repeat-2-suffix8-last | 32 | 106221.5 | 9693.1 | -90.99% | 9 | 16.3% | 84015..249853 | 8362..57009 |

## Full CPU schedstat diagnostic (ns/query; quantized short controls)

| Scenario | A median ns | B median ns | Paired delta | Wins/9 | Zero samples/27 | A/A abs | Valid ratios/9 |
|---|---:|---:|---:|---:|---:|---:|---:|
| small-empty | 1193.1 | 1201.6 | -5.88% | 5 | 0 | 15.3% | 9 |
| small-one | 3596.4 | 4002.1 | -0.05% | 5 | 0 | 5.5% | 9 |
| small-seven-broad | 13545.7 | 12003.7 | -0.03% | 5 | 0 | 25.0% | 9 |
| eight-broad | 19996.8 | 3942.8 | -89.09% | 9 | 4 | 17.1% | 9 |
| wide-no-broad | 22609746.7 | 20493097.5 | +0.69% | 4 | 0 | 18.2% | 9 |
| wide-broad-first | 62478.9 | 62592.9 | +0.10% | 4 | 1 | 19.1% | 9 |
| wide-broad-last | 48247046.2 | 124983.3 | -99.73% | 9 | 1 | 26.2% | 9 |
| wide-broad-last-dense-suffix | 40228538.5 | 373977.8 | -99.19% | 9 | 0 | 20.8% | 9 |
| wide-empty-first | 62502.7 | 61802.7 | +0.03% | 4 | 6 | 23.9% | 9 |
| wide-repeat-dot-first | 62439.1 | 0.0 | -100.00% | 6 | 8 | 0.2% | 8 |
| wide-no-broad-bare-first-hits0 | 15982.9 | 49335.3 | +234.15% | 0 | 3 | 49.4% | 9 |
| wide-no-broad-bare-first-hits1 | 58121.0 | 100849.6 | +104.47% | 2 | 0 | 41.0% | 9 |
| wide-no-broad-bare-first-hits20 | 23222.2 | 62488.2 | +102.82% | 1 | 2 | 73.7% | 9 |
| repeat-1-suffix0-none | 107415.6 | 122428.9 | +15.79% | 4 | 4 | 82.1% | 9 |
| repeat-1-suffix0-first | 7978.0 | 0.0 | -100.00% | 4 | 18 | 100.0% | 5 |
| repeat-1-suffix0-last | 153198.3 | 0.0 | -100.00% | 8 | 11 | 100.0% | 9 |
| repeat-1-suffix1-none | 152357.7 | 191808.7 | +25.89% | 4 | 2 | 26.2% | 9 |
| repeat-1-suffix1-first | 13871.6 | 0.0 | -100.00% | 5 | 18 | 232.8% | 5 |
| repeat-1-suffix1-last | 124935.1 | 0.0 | -100.00% | 8 | 12 | 81.6% | 9 |
| repeat-1-suffix7-none | 129079.2 | 124989.5 | -13.67% | 5 | 1 | 25.7% | 9 |
| repeat-1-suffix7-first | 14863.0 | 0.0 | -100.00% | 4 | 17 | 100.0% | 6 |
| repeat-1-suffix7-last | 125152.3 | 0.0 | -100.00% | 9 | 14 | 100.0% | 9 |
| repeat-1-suffix8-none | 124925.2 | 125012.7 | +51.39% | 3 | 5 | 47.1% | 9 |
| repeat-1-suffix8-first | 21946.8 | 0.0 | -100.00% | 7 | 11 | 35.9% | 9 |
| repeat-1-suffix8-last | 185027.4 | 0.0 | -100.00% | 8 | 7 | 46.1% | 9 |
| repeat-2-suffix0-none | 168104.4 | 129153.6 | +5.25% | 4 | 2 | 34.6% | 9 |
| repeat-2-suffix0-first | 15626.0 | 14512.4 | -7.20% | 4 | 12 | 76.3% | 7 |
| repeat-2-suffix0-last | 316095.0 | 0.0 | -100.00% | 9 | 7 | 100.0% | 9 |
| repeat-2-suffix1-none | 133520.6 | 183187.6 | +29.13% | 2 | 4 | 68.1% | 8 |
| repeat-2-suffix1-first | 15845.3 | 0.0 | -100.00% | 5 | 13 | 80.4% | 7 |
| repeat-2-suffix1-last | 124840.4 | 0.0 | -100.00% | 9 | 11 | 50.2% | 9 |
| repeat-2-suffix7-none | 109841.4 | 122738.2 | -1.90% | 5 | 8 | 30.0% | 9 |
| repeat-2-suffix7-first | 15590.5 | 0.0 | -100.00% | 4 | 18 | 100.0% | 6 |
| repeat-2-suffix7-last | 62759.3 | 0.0 | -100.00% | 8 | 13 | 67.0% | 9 |
| repeat-2-suffix8-none | 124952.8 | 124937.2 | -37.52% | 6 | 6 | 17.6% | 9 |
| repeat-2-suffix8-first | 15622.2 | 31176.6 | -7.26% | 3 | 14 | 100.0% | 6 |
| repeat-2-suffix8-last | 122683.0 | 0.0 | -100.00% | 9 | 12 | 32.4% | 9 |

## Native gate still not met

No native Cargo, rg process, test ELF or subprocess parity executed for V2. Read-only plan identified valid actual host rg15.2.0, pinned Core6b35, source archive, correct AGENTS package command, but no ready protocol/process-host/working-context rlibs and limited tmpfs headroom. Native test plan is retained for owner only, not a next action for failed V2. No shared source, pins/Forge, application edits, deletion or publication. No remeasure solely to chase favorable ordinary noise.
