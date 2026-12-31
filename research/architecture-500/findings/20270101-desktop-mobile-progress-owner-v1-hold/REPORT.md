# Desktop mobile progress-row discovery owner V1 — HOLD (measured negative)

**Base:** Proteus-desktop `d8be13bd603ce4307ec108d38172403882690790`. **Candidate:** `src/ui/chat/mobile/projection.rs`, standalone patch SHA-256 `bbbf72335d59d6db567dc4e619d10365364e063c018d82585d729d41f1e92159`, stable patch-id `c7ceba6888af6873c30d130077aed7ced87b6cf6`; preimage Git blob `4a13c089c15028a5f451dd2c33db54bdeb2c307d`, postimage `004473332001d720f1d0c023056fc0740c5fd271`. No application branch, pins, wire/contract, or authority changes.

## Hypothesis and scope

Both live mobile snapshot and older row page already discover duplicate task progress rows using `ProgressRows`. The details pass starts a second discovery owner over the exact same immutable transcript slice for footer/chain projection. The candidate hands the first owner to the details pass, preserving its discovered positions and adaptive thresholds. The real producer admits completed task/subagent bindings in active root turns; no demonstrated frequency of a 4K/16K-row active sequence, and no real-user sessions were examined.

The isolated Rust fixture uses extracted actual Desktop row selection, `project_details`, `ProgressRows`, tool grouping, footer and scalar cache, with exact pinned Core contract declarations and remote DTOs. Source-shaped synthetic inputs, not a Core replay or native UI. A/A+B System timings cover repeated local projection, with separate requested-allocation and discovery-observer ELFs; no real transport, layout/GPU, full client RSS/PSS or first-visible latency claim. 39 scenarios × cold/warm exact serialized equality in all three modes (234 old/new comparisons). 1,488 initial process records: 6 case/parity invocations, 78 diagnostic, 351 Counting, 1,053 timing. The unchanged System ELF focused repeat ran 587 records (2 case/parity + 585 timing; 195 balanced A/A+B triples). No fixture algorithm change between initial/repeat.

## Actual measurements

CPU medians per local projection; percentage is median paired B/mean(old A0,A1), not necessarily the quotient of separate medians. A/A is median max/min of paired baseline measurements.

| Scenario | Initial paired CPU | Repeat paired CPU | Pooled old → new CPU median | Pooled paired CPU | A/A | Pooled B wins |
|---|---:|---:|---:|---:|---:|---:|
| Empty live projection | +12.62% | +11.35% | 23.272 → 26.729 ns | **+12.09%** | 7.72% | 3/24 |
| Late compatible task, 4,096 prior rows | −6.33% | −6.38% | 66.990 → 63.097 µs | −6.33% | 3.75% | 18/21 |
| Late compatible task, 16,384 prior rows | −13.83% | −20.46% | 171.272 → 144.356 µs | **−16.96%** | 4.07% | 20/21 |
| Late conflicting binding, 4,096 prior rows | −0.45% | −5.69% | 69.296 → 66.719 µs | −4.94% | 6.09% | 15/21 |
| Missing card, 4,096 prior rows | −6.45% | −7.29% | 65.539 → 61.206 µs | −7.14% | 3.20% | 17/21 |

Actual diagnostic late-compatible 4,100 physical rows: first owner visits 4,099 predicates in both arms; details discovery 4,099 → 0; conflict details 4,100 → 0. At 16,388 physical rows, details discovery 16,387 → 0. These are predicate visits, not hardware instruction counts or memory reads. For simple late4K Counting, calls 818 → 817; cumulative requested allocation 139,281 → 139,249 B; added peak 73,898 B unchanged, retained output 64,695 B unchanged. The 16K case likewise saves one 32 B request, no material retained/peak improvement. Late dense64 peak delta 68,290 → 67,778 B; no app memory claim.

No stable material CPU regression certified in focused nonempty ordinary/adaptive controls: pooled ordinary 1/16/50/100/4096 ratios +0.90%, −3.23%, −0.94%, −2.56%, −2.08% respectively (within/near measured A/A). Early dense 31/32/33 with 512 filler pooled −0.96%, +1.13%, +2.07%; early dense64/4096 −0.65%. However actual early64 diagnostic second-pass discovery 64 → 4,163 and sort 0 → 1, candidate comparison count 4,160 → 2,210. Sharing adaptive state is not a universal reduction in work even when this timing control is neutral. Late dense64 pooled −4.10%.

**Rejected ordinary gate:** empty live first series 0/9 B wins and 8/9 B above both old measurements; repeat 3/15 wins and 10/15 above both. Pooled 3/24 wins, 18/24 above both, median paired absolute loss +2.845 ns, wall +12.27%. Tiny absolute overhead, but repeatable and beyond the declared A/A ordinary criterion. No attempt to reinterpret it as a pass. Target gates passed; ordinary gate did not.

## Reproducibility and decision

Actual Rust 1.100.1; fresh retained System/Counting/Diagnostic ELFs 720,696 / 737,264 / 733,016 B, respectively SHA-256 `4a8b8219d3484ddea286092f588963ae7bc4526f4f892b3c1073262b486c4b3c`, `ff6f453255235f84723f61dd47669a60b0346348e4321eb0a237ca73a8282f7e`, `d3f78604955994967d868761c6c52b058d77445188c9178af0e63f44ac75457a`. Same verified 16 Linux dependency artifact packages / 31 files, dependency receipt `69537905d3fe1ffa897dcb65c24c0cd4e35f1e562aa9386865eabc380d33919b`; genuine offline fixture lock SHA-256 `667f38053b55efbfb623eb475ab34ba4d069fc9a6e95465916d7a757cc738d8c` (30 locked deps, 14 target-only). Fixture V1.4 source recipe `19dcbd7f515ee31716aca21d888153eae463e4f3752464198efbe278047d8b18`; prior fixture admission/compile failures preserved; only two synthetic include-header comments were corrected, no production or fixture algorithm edit. Actual initial and focused raw logs and all paired metrics independently rederived and matched.

| Evidence | Initial SHA-256 | Focused repeat SHA-256 |
|---|---|---|
| Raw results | `c5a34089d9676713a39bf4aa2cc5890103539cd45f8c2cfbcf2c75a2d150be1a` | `c4b72d18180cfa8e2e6f04dcc650785715d3daa1a07903cb32707cdbf0248319` |
| Summary | `618d38e10e5b8596ec2a7096038e563798bc7fb637b72c16d79b754652678337` | `1fa7377e9e7a5c670c36172402d32c4206a90718bdc9808cec894a35e61f3b23` |
| Completion | `b727ef405071e4747eea83a4b3d91dff6650caa0bcda2945eda387562eccd524` | `bb8f9ded169ac21f94b30b0d8026883236a14fc9abf3838f37e131d01e3dc012` |
| Plan | `14d9eb8cbbadcabcf62a3a910bd58426634595800d4c7c67746c9461b7ad5523` | `92391adbcfd0cb80e988bf84df22a18a44f0d7f62da03cf185a60207922481c1` |

**HOLD, no numbered acceptance.** Native Desktop candidate tests were not built/run because the measured ordinary gate failed. No claim of production latency/FPS/RAM. A possible genuinely source-level simplification, not a compiler-layout workaround: leave discovery ownership in the caller and lend `&mut ProgressRows` to the details phase; skip detail projection entirely when `indices.is_empty()`, since the current helper only iterates those indices and does no visible work otherwise, including queue-only snapshots. This is optional future source work and needs new full ordinary/target/adaptive evidence; do not claim it fixes the measured regression. Given the narrow conditional target and negligible memory savings, leaving V1 rejected is reasonable rather than tuning it for quota.


Raw pieces reconstruct the exact original results in raw-parts.json concat_order. Summary and completion files are exact.
