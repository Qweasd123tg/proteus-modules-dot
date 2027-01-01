# HOLD: skill-pack reverse disabled membership (V1 product, V1.2 exact fixture/guard)

Actual Modules `1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c`, tree2141edae…, pinned Core6b35ec5…, Rust1.100.1. Independent product patch SHA `26f04d368f95a61bcde4a575ae432406501f7ffe37ca7db9ff60516ed4d0dfc0` (discovery.rs helper, lib.rs test-only; no shared product source applied). Unchanged V1.1 fixture SHA829b06b7d9921eafa48f276411549f3de1d310bc0b2633c0b2021ec5e6c7c6ee, manifest b94144933293fc0f761d5068475250abf1a750ca76c3e06dd6948c60c441f572; V1.2 guard c61631a8317b03176c11a6af74826d475a5ac3c7e5833c1cbf7ce700758d97a3 and exact reviewed supervisor/own-child helpers. Current actual source remains pristine. No native test or count.

## Decision

**HOLD.** Legal wide stale lists improve greatly, but actual same-ELF threshold ordinary all-hit/duplicate cases are consistently slower. More importantly, the legal wide repeated-disabled-ID + duplicate-skill-ID case regresses 0.740→1.217 ms median CPU (+68.16% paired, all nine worse; median paired absolute +489.84 µs, A/A CPU spread6.91%, matching wall+68.18%). This is a material regression, not just a few-nanosecond ordinary branch; no native or repeat needed to claim acceptance. All three n=9/d=9 controls also adverse (+35.76%, +39.81%, +28.56%, pair +0.198/+0.199/+0.153µs respectively, A/A1.28/5.83/3.09%, wins1/0/0 of9). The all-stale 128×10,000 target 3.389→0.636 ms, paired−81.35%, nine wins; 4k stale1.342→0.254 ms, −81.50%, nine wins. All initially disabled 3.430 ms→0.846 µs is a conditional legal scenario because stock `enabled &= !contains` still evaluates membership, but no natural prevalence claim. New enabled count can early exit, not counted. Keep stock.

The old equality loop checks string length before bcmp; repeated short identical disabled ID misses most longer IDs cheaply. New binary ordering uses memcmp for each occurrence plus walks the same equal skill-ID range again even when those members are already false and other skills remain enabled. Actual optimized code contains these loops; model comparisons in wide duplicate case fall 1,090,019→270,000 yet CPU rises, so comparison count alone is not a timing proxy. This is a source-level explanation consistent with the measured result, not a sampled causal percentage. Do not threshold-tune the rejected patch simply to increase patch count.

## Exact independent verification

Complete receipt SHA `fe02e03c6f1fa1ebdc90a207cfbd80fcfccdd7b2cdc32224e910f48927f4a6c2`, actual raw `192084ffb45a7484d1840b5bb3956bada29a3315989d551c520d5de87a494d2a`, timing `7977029cde50aafe9f12e7b3404c32857905b9dfa7af9b642e7960716a9850f8`, counts `fddb4d07c9552cfcd59c38bba0b7357b53b6b002af2e95d59ff1637754ee46c3`. All 95 child records decoded and independently checked exact command, exit0, no truncation/stderr, full stdout SHA/bytes, WNOWAIT group cleanup no remaining descendants/errors, resource floors. Both actual System/Counting ELF identities and linked entry/exit match frozen receipt: System cbe46fafbceaed1f06cbd51633fb1b6bf93b0cd56f7a9a99c0a7ca9f3e1710c2 (4,616,872B), Counting91d4258359f929dd4864bb6c78dcf1ee51d1dfffa83e5fd69cff0575d48536c3 (4,583,392B), compile receipts exact. Independent reconstruction of 837 System timing rows, 62 Counting rows, both 31-case parity sets exactly matches recorded derivative files. Minimum sampled workspace15,721,967,616 B, tmp5,225,631,744 B, host MemAvailable9,603,059,712 B; cgroup unobservable (no unlimited claim).

All 31 Counting A/B records **exactly identical** except arm (includes input-owned baseline, calls/bytes/freed/live/peak at return and after output drop). Small controls 0 allocation/extra peak. All128 controls one16,384 B stable-sort scratch allocation/freed during operation, exact same extra requested peak16,384 B. No measured memory win/penalty in requested accounting; not RSS/PSS. Separate model compares same sorting + membership output and counts ID predicate calls only (sorting omitted and not instrumented timed functions). Actual legal large settings lists manually/API possible but prevalence unverified; synthetic all-stale/model not full application. Native discovery IO/serde YAML/FS/IPC and tool response excluded. Input clones prepared outside timed window, returned owned docs held and dropped outside, actual stable sort included both. System separate from Counting atomics. Paired delta = median across nine disjoint three-arm groups of B/mean(A1,A2)−1; AA spread shown median |A1−A2|/mean(A1,A2); absolute A/B medians separate. No application performance claim.

| Case | Median CPU A → B (ns) | Paired CPU | Paired wall | AA CPU spread | B wins | Model membership comparisons A → B |
|---|---:|---:|---:|---:|---:|---:|
| empty | 14.37 → 16.24 | 12.13% | 12.02% | 7.44% | 1/9 | 0 → 0 |
| empty-wide | 14.42 → 15.61 | 4.32% | 4.38% | 10.81% | 2/9 | 0 → 0 |
| one-empty | 15.76 → 16.84 | 11.58% | 11.72% | 14.85% | 3/9 | 0 → 0 |
| one-match | 20.49 → 22.82 | 12.62% | 12.71% | 18.53% | 2/9 | 1 → 1 |
| one-wide-stale | 26733.47 → 25740.51 | -2.72% | -2.72% | 7.93% | 7/9 | 10000 → 10000 |
| eight-eight | 574.41 → 605.91 | 5.79% | 5.91% | 7.64% | 4/9 | 64 → 64 |
| eight-nine | 584.42 → 599.31 | 2.72% | 2.73% | 3.65% | 1/9 | 72 → 72 |
| nine-eight | 695.90 → 712.96 | 1.70% | 1.65% | 4.63% | 2/9 | 72 → 72 |
| nine-nine | 692.73 → 714.02 | 4.14% | 4.14% | 8.26% | 2/9 | 81 → 47 |
| nine-nine-all-hit | 573.68 → 769.18 | 35.76% | 35.80% | 1.28% | 1/9 | 45 → 62 |
| nine-nine-all-hit-duplicates | 496.57 → 689.28 | 39.81% | 40.00% | 5.83% | 0/9 | 38 → 56 |
| nine-nine-mixed-duplicates | 544.34 → 691.49 | 28.56% | 28.59% | 3.09% | 0/9 | 58 → 59 |
| sixteen-one | 583.29 → 593.88 | 5.29% | 5.29% | 6.96% | 4/9 | 16 → 16 |
| sixteen-128 | 5281.18 → 5281.55 | 1.93% | 1.92% | 6.12% | 4/9 | 1508 → 668 |
| sixteen-wide-stale | 436144.17 → 329967.23 | -23.35% | -23.38% | 4.08% | 9/9 | 160000 → 51172 |
| catalog128-empty | 3801.74 → 3929.47 | 2.08% | 2.36% | 5.44% | 2/9 | 0 → 0 |
| catalog128-one | 4422.90 → 4364.23 | 1.74% | 1.75% | 2.87% | 4/9 | 128 → 128 |
| catalog128-eight | 6441.14 → 6544.79 | 1.10% | 1.11% | 4.85% | 4/9 | 1024 → 1024 |
| catalog128-nine | 6650.27 → 4855.24 | -29.57% | -29.60% | 5.69% | 9/9 | 1152 → 81 |
| catalog128-128-mixed | 46839.11 → 12269.56 | -74.48% | -74.50% | 5.12% | 9/9 | 15844 → 1159 |
| catalog128-1000-stale | 335052.72 → 64982.45 | -80.53% | -80.54% | 5.20% | 9/9 | 128000 → 8993 |
| catalog128-4000-stale | 1341510.91 → 253944.90 | -81.50% | -81.51% | 2.26% | 9/9 | 512000 → 35970 |
| catalog128-10000-stale | 3389230.53 → 635690.50 | -81.35% | -81.35% | 5.40% | 9/9 | 1280000 → 89923 |
| catalog128-wide-varied | 1590504.04 → 611940.71 | -61.37% | -61.38% | 3.05% | 9/9 | 1280000 → 82481 |
| catalog128-wide-mixed | 366165.00 → 143754.88 | -61.10% | -61.12% | 5.67% | 9/9 | 138304 → 19552 |
| catalog128-all-early | 24966.29 → 11366.24 | -54.36% | -54.40% | 9.55% | 9/9 | 8256 → 1279 |
| catalog128-all-late | 3407082.97 → 647708.94 | -81.37% | -81.38% | 3.81% | 9/9 | 1288256 → 91202 |
| catalog128-all-initially-false | 3430283.42 → 846.33 | -99.98% | -99.98% | 4.40% | 9/9 | 1280000 → 0 |
| catalog128-sparse-enabled | 3391225.17 → 656770.89 | -80.26% | -80.25% | 3.81% | 9/9 | 1280000 → 89923 |
| catalog128-duplicate-docs-and-ids | 740052.58 → 1216827.67 | 68.16% | 68.18% | 6.91% | 0/9 | 1090019 → 270000 |
| selected-body-small | 441.80 → 448.81 | -2.37% | -2.92% | 12.14% | 5/9 | 12 → 12 |

Exact independent public-safe per-case pair ratios and allocations, no absolute argv/private paths/timestamps:
- `audit-part1.json` 28062 B SHA 20339ee6d13bd07cb347ca2a2765d9fb23c0787594cd480968ddc9dee4bf6698
- `audit-part2.json` 28393 B SHA 9fc38d40a677cf650dcd416ea794aad61142290d94b574f43bec4e94842e8c2d
- `audit-part3.json` 28798 B SHA 9d37b806da1978e9656a388068228aa3109ed244078c25c9af8b1cbaedc7caee
- `audit-part4.json` 25353 B SHA dc86ff29e7724d026de41155c1115e3c01a0883e5d83da2d2f60c123274b117e
 Original raw and artifacts preserved in exact phase output; root owns publication. No native run, cache addition (YAML plan remains optional for other work), source edits or further execution.