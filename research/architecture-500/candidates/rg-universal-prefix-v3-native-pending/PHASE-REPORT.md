# rg-search V3 fused root-witness standalone phase

Target measured PASS, V2 decisive ordinary early-root regression removed. Strict complete ordinary gate still CONDITIONAL: two repeated-path controls show positive wall paired medians but noisy A/A; do not claim verified no material regression or publish/accept until coordinator decides. Native resource gate remains blocked. No source retuning. V2 measured HOLD report retained. V3 source proof REPORT.md exact6ea75142d82305c38fe9897e88d6df524aded1d120be765b22ded39452fcafaf; both source peers GO.

## Scope and exact artifacts

Actual latest Modules main1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c verified GitHub compare identical during prior planning. Candidate SHA6ee5cf99c7d0156bdebd5e8b29c95814ee53555c61b5c3fb57879d4eea952784 patch-id086afcb732408f986a71502a139f1817b9779f78, lib pre0a44fbac→3e3a3cc1/tests5ddc7ca5→00722a77. Original pins/lock, source unchanged during compile/measurement, no shared app edits. Seven exact source helpers (including original lazy traversal with bool witness) and old cache predicate loop, pinned SearchQuery shape. Phase main b7a25d50b739295d0a9f44ea7c4f8b68f254094908c29d8899badaa6a893bda0, new abd07531feeee491ce7e3bd23393e2eebdf598e0b7a0ab03241ca95bea059986, old aba46f4171d2ba24cb9f6aaa8ebb95c5a938b980e4860b4484f1cb7929c39778, query d517e7d0e9a3816ffe14a4e176dcaaa1ce9ac017c74499abba6893039642ff10. Exact original V2 old/query and 37 scenarios plus one hidden-witness early-root 20-hit control.

Exclusive CPU7 compile:
`taskset -c 7 rustc --edition 2024 -O phase/main.rs -o ./phase-bench`
Rustc1.100.1 20ddd0171 SHA4b5fa0c9e8728ad557ac46724cfeee63b8e5849dd3c3e93f9f21ff32967730df, exit0, fresh ELF4,658,168B SHAe3fcb036834014d5284d457f597918e322f260c1384be958e3c14d87e485e32c BuildID a29a7d5554264efffe9101c5e588612f9a3f49b1. Build log SHA2018eb5cee705f710a0cdf541d52960ded962f67c94408f01c61d99ce2d17a99 only fixture use_case unused warnings. Exclusive measurement `taskset -c 7 ./phase-bench` exit0; all38 scenarios actual Command program/args/cwd and accepted count equality, synthetic streams all rows accepted. 1026 printed timing rows, 74,793B SHA1e66b32cdc8cc42a86f5527ff595a8896b76101a5b3c0bb5d8c180b2249c1bb1, stderr empty SHA e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855. File creation→last-write93.556s (not independently process elapsed). All measured from single same-image System allocator and source-linked root planner plus path-filter/cache closure and owned query/Command disposal; no raw rg/JSON/tool transport/subprocess execution, no allocation/PSS measurement. Native raw parser parity/init/ToolModule tests staged only, no native Cargo.

Conditional target source math: original 1000 concrete prefix stems + universal last, 1000 distinct docs misses in prior-path cache, exact 1000 directory probes on **both** old and V3, 1,001,000 prefix comparisons→1,000 trivial empty first predicates. Existing same one rg child command and suffix predicate, no internal rg traversal or probe saved. Source count conditional from fixture shape (native actual counters not run). No prevalence claim.

## Target and ordinary

Target broad-last wall52.684ms→1.367ms, median paired−97.53%,9/9, CPU52.678ms→1.344ms paired−97.58%,9/9, A/A absolute25.1%. Dense suffix wall38.545ms→1.981ms paired−95.66%,9/9; CPU38.506ms→1.882ms −95.57%,9/9. Removed previous V2 large regression without extra standalone pre-scan: bare no-universal 0hit wall13.779→12.706µs paired−5.02%,6/9 A/A21.7%; 1hit12.133→11.512µs −5.41%,6/9 A/A13.2%; 20hit21.117→20.352µs −17.63%,5/9 A/A37.0%. Early bare with hidden later universal (intentionally no mutation) wall803.481→796.428µs, paired+2.13%,4/9 within A/A30.0%. Small controls within A/A or clear wins. Broad-first and equivalent first spellings mostly neutral/positive, no stable adverse control there. Dense ordinary no witness wall24.400→18.878ms paired−7.90%,6/9 within A/A17.6%; no acceleration claim there.

Remaining noisy repeated cases warrant honest caution: suffix1 single-file no broad wall116.109→148.606µs median paired+26.58%,3/9, A/A42.2% (CPU coarse with zeros); suffix7 two-file broad-last wall132.010→158.702µs paired+39.42%,3/9 vs A/A33.5%, CPU median paired+0.02% (coarse zeros). Neither stable adverse all/most brackets beyond A/A; however this one matrix cannot certify strict no-regression. Retain all samples, do not discard controls. Coordinator may authorize same unchanged exact binary ordinary repeat or hold; no more source tuning. Native pending if phase gate eventually GO; no native claim.

CPU schedstat granularity in this environment produces zero short samples and CPU/wall skew; don't claim -100% CPU or infer zero work. Large target wall robust. Baseline each bracket=(A1+A2)/2, A/B columns medians separately vs paired delta median signed percentages. Wins=B<A. A/A abs median |100*(A2−A1)/A1|, includes noise, not confidence interval. CPU denominators zero omitted from percentage only, valid count shown, all raw zeros retained. Wall none zero. Nine balanced triples scenario order A1,B,A2; B,A1,A2; A1,A2,B repeating.

## Full wall (ns per admitted phase query)

| Scenario | Repeats/arm | A median ns | B median ns | Paired delta | Wins/9 | A/A abs | A range ns | B range ns |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| small-empty | 10000 | 1488.3 | 1408.5 | -4.90% | 6 | 21.2% | 1069..2105 | 1143..1853 |
| small-one | 4000 | 4405.8 | 4766.3 | +4.94% | 3 | 22.0% | 3154..6179 | 3294..9224 |
| small-seven-broad | 1000 | 18812.4 | 12393.2 | -37.36% | 9 | 17.9% | 13211..26131 | 7679..16144 |
| eight-broad | 1000 | 20924.9 | 14459.4 | -30.87% | 8 | 24.2% | 17114..48909 | 10040..40653 |
| wide-no-broad | 32 | 24399961.2 | 18878433.4 | -7.90% | 6 | 17.6% | 17680008..26720154 | 15005265..29099836 |
| wide-broad-first | 64 | 205142.2 | 86517.3 | -35.03% | 8 | 34.9% | 81343..329725 | 56653..178252 |
| wide-broad-last | 32 | 52684349.5 | 1367043.2 | -97.53% | 9 | 25.1% | 42284847..91105810 | 1119152..3473037 |
| wide-broad-last-dense-suffix | 32 | 38545329.9 | 1981203.7 | -95.66% | 9 | 10.5% | 33153170..58916329 | 1321732..2205759 |
| wide-empty-first | 64 | 69898.4 | 56582.4 | -17.77% | 8 | 14.5% | 46458..152713 | 48193..124943 |
| wide-repeat-dot-first | 64 | 66363.0 | 62768.0 | +0.47% | 4 | 27.8% | 51060..95868 | 43303..98324 |
| wide-no-broad-bare-first-hits0 | 256 | 13779.4 | 12706.1 | -5.02% | 6 | 21.7% | 10846..20964 | 10443..18234 |
| wide-no-broad-bare-first-hits1 | 256 | 12133.0 | 11512.2 | -5.41% | 6 | 13.2% | 10498..18745 | 9851..22248 |
| wide-no-broad-bare-first-hits20 | 256 | 21117.3 | 20351.6 | -17.63% | 5 | 37.0% | 15173..66675 | 11774..24426 |
| wide-early-root-hidden-broad-hits20 | 128 | 803480.6 | 796427.6 | +2.13% | 4 | 30.0% | 664514..975515 | 619312..1648671 |
| repeat-1-suffix0-none | 32 | 91200.4 | 136801.4 | -6.67% | 5 | 23.1% | 62546..406502 | 68220..299689 |
| repeat-1-suffix0-first | 128 | 6494.8 | 4701.7 | -25.43% | 6 | 40.3% | 3588..12692 | 3735..8440 |
| repeat-1-suffix0-last | 32 | 95731.7 | 81495.4 | -3.51% | 5 | 31.4% | 57440..193133 | 55424..340771 |
| repeat-1-suffix1-none | 32 | 116108.9 | 148605.6 | +26.58% | 3 | 42.2% | 80270..187777 | 80916..241146 |
| repeat-1-suffix1-first | 128 | 6916.3 | 7970.9 | +11.04% | 3 | 102.1% | 3883..12608 | 3939..13089 |
| repeat-1-suffix1-last | 32 | 143273.6 | 109265.3 | -38.09% | 5 | 65.3% | 72336..1023724 | 55520..165029 |
| repeat-1-suffix7-none | 32 | 118026.0 | 149890.4 | -6.92% | 5 | 41.1% | 74429..264306 | 55332..318197 |
| repeat-1-suffix7-first | 128 | 5924.6 | 8513.3 | -10.92% | 5 | 35.0% | 4832..13634 | 4718..21003 |
| repeat-1-suffix7-last | 32 | 82133.8 | 66956.8 | -9.14% | 7 | 49.2% | 62875..100212 | 54363..184348 |
| repeat-1-suffix8-none | 32 | 91395.0 | 85227.1 | -6.75% | 6 | 39.7% | 72702..170855 | 63121..112479 |
| repeat-1-suffix8-first | 128 | 5942.8 | 5616.6 | -6.75% | 7 | 24.6% | 5264..12932 | 4799..11594 |
| repeat-1-suffix8-last | 32 | 80545.2 | 76548.1 | -13.17% | 5 | 44.5% | 69064..145405 | 62390..156492 |
| repeat-2-suffix0-none | 32 | 103467.5 | 111712.4 | -1.08% | 5 | 22.8% | 82690..140742 | 72470..148108 |
| repeat-2-suffix0-first | 128 | 8833.1 | 7638.7 | +3.80% | 4 | 10.3% | 5936..17090 | 6070..26858 |
| repeat-2-suffix0-last | 32 | 95919.2 | 105309.9 | -4.42% | 5 | 50.6% | 62912..111983 | 55149..150916 |
| repeat-2-suffix1-none | 32 | 58619.3 | 57995.0 | -1.76% | 6 | 4.2% | 55956..104357 | 54973..118522 |
| repeat-2-suffix1-first | 128 | 6819.2 | 7228.5 | -5.84% | 6 | 7.6% | 6282..14926 | 6296..29712 |
| repeat-2-suffix1-last | 32 | 107686.5 | 94163.8 | -6.29% | 6 | 51.3% | 65682..386237 | 58309..263546 |
| repeat-2-suffix7-none | 32 | 100527.0 | 81759.7 | +0.45% | 4 | 17.0% | 66466..146380 | 57948..187013 |
| repeat-2-suffix7-first | 128 | 12584.2 | 11417.5 | +3.73% | 4 | 42.2% | 9995..22859 | 7485..27667 |
| repeat-2-suffix7-last | 32 | 132010.1 | 158702.2 | +39.42% | 3 | 33.5% | 63038..282673 | 56509..215344 |
| repeat-2-suffix8-none | 32 | 183244.6 | 142825.1 | -2.16% | 5 | 28.8% | 84310..551224 | 62992..636917 |
| repeat-2-suffix8-first | 128 | 14756.7 | 10227.6 | -3.49% | 5 | 40.9% | 7845..22223 | 7683..19891 |
| repeat-2-suffix8-last | 32 | 88036.4 | 65742.6 | -22.00% | 7 | 19.9% | 66059..121760 | 57818..103495 |

## Full CPU schedstat diagnostic (ns/query, caveat coarse/zero samples)

| Scenario | A median ns | B median ns | Paired delta | Wins/9 | Zero samples/27 | A/A abs | Valid ratios/9 |
|---|---:|---:|---:|---:|---:|---:|---:|
| small-empty | 1599.0 | 1587.7 | -10.13% | 6 | 0 | 20.6% | 9 |
| small-one | 4557.8 | 4931.9 | +5.22% | 4 | 0 | 22.8% | 9 |
| small-seven-broad | 18025.9 | 12000.8 | -31.66% | 8 | 0 | 25.4% | 9 |
| eight-broad | 20103.7 | 15996.6 | -38.51% | 8 | 0 | 29.0% | 9 |
| wide-no-broad | 24428149.5 | 18479912.7 | -8.04% | 6 | 0 | 17.7% | 9 |
| wide-broad-first | 136453.4 | 109328.9 | -35.46% | 8 | 0 | 24.1% | 9 |
| wide-broad-last | 52677856.4 | 1343693.0 | -97.58% | 9 | 0 | 25.1% | 9 |
| wide-broad-last-dense-suffix | 38506479.7 | 1882295.0 | -95.57% | 9 | 0 | 10.7% | 9 |
| wide-empty-first | 62536.2 | 62506.2 | -0.22% | 5 | 1 | 12.2% | 9 |
| wide-repeat-dot-first | 64094.1 | 62492.9 | -1.96% | 6 | 0 | 4.7% | 9 |
| wide-no-broad-bare-first-hits0 | 15408.7 | 15605.2 | +16.92% | 3 | 3 | 44.3% | 9 |
| wide-no-broad-bare-first-hits1 | 15612.5 | 15621.7 | -1.75% | 4 | 7 | 8.9% | 8 |
| wide-no-broad-bare-first-hits20 | 20629.9 | 16111.9 | -27.00% | 6 | 0 | 21.8% | 9 |
| wide-early-root-hidden-broad-hits20 | 797324.2 | 795280.3 | +1.90% | 3 | 0 | 27.2% | 9 |
| repeat-1-suffix0-none | 124680.2 | 127735.3 | -14.51% | 5 | 3 | 29.9% | 9 |
| repeat-1-suffix0-first | 0.0 | 0.0 | -100.00% | 4 | 21 | 100.0% | 4 |
| repeat-1-suffix0-last | 125009.6 | 124800.2 | -1.14% | 5 | 6 | 52.2% | 8 |
| repeat-1-suffix1-none | 115980.2 | 142790.6 | +54.18% | 3 | 2 | 39.5% | 9 |
| repeat-1-suffix1-first | 0.0 | 0.0 | -100.00% | 1 | 22 | nan% | 1 |
| repeat-1-suffix1-last | 159636.4 | 125421.9 | -65.12% | 5 | 4 | 50.0% | 9 |
| repeat-1-suffix7-none | 124260.5 | 96148.8 | +3.65% | 4 | 4 | 25.5% | 9 |
| repeat-1-suffix7-first | 14534.6 | 0.0 | -100.00% | 4 | 21 | 100.0% | 5 |
| repeat-1-suffix7-last | 69133.1 | 0.0 | -100.00% | 6 | 12 | 51.6% | 9 |
| repeat-1-suffix8-none | 114195.8 | 124907.8 | +14.82% | 4 | 7 | 65.4% | 9 |
| repeat-1-suffix8-first | 14641.5 | 0.0 | -100.00% | 6 | 18 | 100.0% | 7 |
| repeat-1-suffix8-last | 62848.9 | 124297.9 | +47.87% | 4 | 9 | 100.0% | 8 |
| repeat-2-suffix0-none | 121681.5 | 125023.7 | +5.85% | 4 | 5 | 18.5% | 9 |
| repeat-2-suffix0-first | 8859.4 | 0.0 | -100.00% | 4 | 18 | 100.0% | 5 |
| repeat-2-suffix0-last | 122346.8 | 130034.9 | +6.44% | 4 | 7 | 20.3% | 9 |
| repeat-2-suffix1-none | 62604.4 | 0.0 | -100.00% | 7 | 12 | 9.1% | 9 |
| repeat-2-suffix1-first | 12719.2 | 0.0 | -100.00% | 4 | 18 | 100.0% | 5 |
| repeat-2-suffix1-last | 124998.3 | 121921.0 | -33.14% | 5 | 6 | 60.2% | 9 |
| repeat-2-suffix7-none | 125008.5 | 123433.5 | -5.59% | 6 | 7 | 4.3% | 8 |
| repeat-2-suffix7-first | 15060.3 | 0.0 | -100.00% | 3 | 15 | 13.4% | 5 |
| repeat-2-suffix7-last | 124977.7 | 125431.9 | +0.02% | 4 | 6 | 52.8% | 9 |
| repeat-2-suffix8-none | 171030.7 | 114732.9 | -34.06% | 6 | 4 | 52.3% | 9 |
| repeat-2-suffix8-first | 12703.4 | 22893.0 | -3.45% | 3 | 14 | 51.6% | 6 |
| repeat-2-suffix8-last | 77569.5 | 0.0 | -100.00% | 5 | 11 | 2.1% | 8 |

No native package build, launch of actual rg, app edits, pin/Forge changes, deletion, or publication. Exact native acceptance needs separate resource and phase GO; current cache/disk limitations remain V2 NATIVE-PLAN.md. No native performance claims.
