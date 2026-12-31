# HOLD: sparse ordered transcript-window index V3

**HOLD, zero accepted patches.** Source peer GO; exact isolated optimized Store A/B completed required 648 and focused 180 fresh timing processes. Sparse query/usage gains are real within the controlled synthetic Store phase, but repeated material adverse ordinary text-delta controls fail the acceptance gate. The initially adverse resident-step result did not reproduce. No native Store/TUI validation, whole-app acceleration, application source change, further tuning or accepted patch number.

## Actual source route and hypothesis

Affected files: `packages/cli-rs/crates/store/src/sessions.rs` and `packages/cli-rs/crates/store/src/messages.rs`. Actual `Tui::sync_changes → tabs::sync → retain` on session INFO (known-session usage included) or permissions; also on route changes. Retain keeps routed session, up to two recent short transcripts, permission-held windows, and existing outbox/eviction semantics. Old `State::transcripts` scans every physical Session slot for transcript Some or head_read Some. Paged child reads (200 per page, continue to last) and long-lived known-session metadata can populate many info-only slots while only a few windows remain held. New ordered membership uses exact physical slot index+generation for this union, with centralized creation/retirement. Keep/permission/order/eviction policy unchanged. Pure text CONTENT does not trigger the retain query; neither the user's actual number of known sessions nor their usage-event frequency has been measured.

## Scope and evidence

Base Proteus-tui ce0fb189766649bf7780018b6e11c98e517b1fb9, cumulative #1412 diff2537c24c. Exact A Store reconstructed from HEAD + accepted Store-only diff; B only V3 messages.rs and sessions.rs. 21-file manifests, exact same 122-unit Cargo dependency closure, Rust1.100.1 -O CGU1, matching cache/toolchain, System allocator, CPU8 exclusive. Existing dependency test-profile code, not full release app. Actual Store Data events and exact tabs::retain immutable selection; no TUI frames, loaded message-history or user account measurement. Slots are session records, not messages. Synthetic historical info-only families. No runtime memory/PSS claim.

| Evidence | SHA256 |
|---|---|
| V3 cumulative candidate | `0ace3ef9a11dbcce6f5609040133fa116068c0fcd1752fc9a383c33019583d5e` |
| V3 clean candidate | `5e9734c9d3fc112c0a21e1fa8ecf16e7ca1422e7bb8cd6b0dc94aa80f9c9c51b` |
| Exact fixture | `2dfd1cef437fc3b489ba8e4e6147c2191016811e40067f77ea8856f5dfdaa381` |
| A build plan | `421108e6b133ecddd66f2c56e169ef52b072b5fb079d13d18de898bb82324ba2` |
| B-only resource guard plan | `890f38ce9550e32bb0c42bf5cb6759cdb92580f85e3ad00619ef360119ddc4ea` |
| Source manifest | `52a203d0df9a28a439fe9b953154dd70cc53a07fc11454c24d8227b12a93506c` |
| Dependency manifest | `30db45c945f118739fe927725f8d3099f8bff3e977f45e599639fc98ad0ad857` |
| Shared full cache | `71dfe7e35f8aa2a4befb071641070c76f2bd02084f9ced1b3947973a41b20315` |
| Shared toolchain | `a7f2f35d083fdead2982ddc873378dcbdfdd587d5ed2cc8c266c38f56c7e0111` |
| A optimized Store rlib | `5777e148e36b95cbaed2ec2adc0f5da44f05a8040eb5495513922bfe1732535f` |
| B optimized Store rlib | `7c0c73b496c25ae930af223171e2ca32912f863414a35d12c7f3bfedda47eb61` |
| A fresh ELF | `e8936e9fcfb768ea9506717a2119d834edba40f0225864eab530713dbd3ffe35` |
| B fresh ELF | `dcab63c47b9c9a01ddf3a9021347dc42b464c67804567e08bda83b45d783c2c0` |
| A complete | `eaa5d21ea2cce97f8cf8385d23cc2088eb5fd0be7c7304bb4521a36e1391f1da` |
| B complete | `62ff4742191983d389999804034cb082b55216b7fbf470948cfd6cef9f5ef75e` |
| Cases | `4c246eee569ffa65ae5e9c11b8abd9101fd219e47551d039ed191532c83b4553` |
| Provenance-only runner | `cf96d9fc4de329d210ccbae0606e4e297a9c574fad0fa7d9d5cbccdb7fa93970` |
| Parity | `39425b82c3100ee23aad63b636cc8466cef073c94ff92ffe5e275ea1c46d27e3` |
| All 648 raw results | `7bfb2c3cfda4b9062cf47edcee397518a9080ba283c2d16b1be415e23de62c1f` |
| Summary | `c882d12d092c67088ea61ec362415f1a13ceab04f4c52d8145ed4b51300d82ce` |
| BENCH_DONE | `333360ddf36493189114638c15e6d08b5e289398e02c9f1b1645d63d80238bd8` |

Both parity processes 108/108. 24 required cases ×9 rotating A0/A1/B triples =648 fresh processes, 216 triples, all exit0 and outcome parity, every raw stdout/stderr SHA checked (1,296 logs). A0/A1 same ELF, no omitted runs/outliers. Supplemental/focused repeat not run. CPU thread schedstat zeros are timing quantization, not zero actual CPU. Wall matching phase. Setup outside measured phase; ratios are median of paired ratios, not group-median ratios.

## Required matrix (ns/op; 9 triples)

NA indicates denominator quantized zero in at least one pair. CPU/wall absolute medians, paired B/A0,B/A1, A/A ratio and CPU wins. Broad A/A variance limits causal attribution.

| Scenario n,k,repeats | CPU A0/A1/B | CPU B/A0,B/A1 | CPU A/A | CPU wins A0,A1 | Wall A0/A1/B | Wall B/A0,B/A1 | Wall A/A |
|---|---:|---:|---:|---:|---:|---:|---:|
| retain 0,0,300000 | 63.1/46.4/60.2 | 0.682, 1.193 | 1.531 | 6,3 | 72.7/55.7/65.3 | 0.721, 1.094 | 1.349 |
| retain 1,0,200000 | 31.5/31.4/29.2 | 0.782, 1.144 | 1.002 | 6,4 | 40.3/38.3/39.0 | 0.934, 1.155 | 1.050 |
| retain 1,1,200000 | 195.8/167.6/198.6 | 1.014, 1.221 | 1.113 | 4,3 | 211.8/174.6/201.9 | 0.953, 1.334 | 1.093 |
| retain 10,1,200000 | 188.4/173.6/235.0 | 1.247, 1.485 | 1.299 | 3,3 | 203.4/179.3/230.2 | 1.220, 1.525 | 1.250 |
| retain 50,3,100000 | 672.4/663.1/597.7 | 1.031, 0.857 | 1.235 | 4,5 | 702.8/685.8/610.6 | 0.954, 0.864 | 1.200 |
| retain 10,10,60000 | 1457.0/2027.8/2056.4 | 1.483, 1.145 | 0.719 | 3,3 | 1500.9/2038.3/2080.6 | 1.520, 1.252 | 0.736 |
| retain 50,50,20000 | 7198.3/6888.3/7217.7 | 1.408, 0.837 | 1.110 | 3,5 | 7306.1/7002.7/7468.3 | 1.276, 0.846 | 1.109 |
| retain 1000,0,30000 | 4517.2/3603.7/0.0 | 0.000, 0.000 | 1.067 | 9,9 | 4510.2/3571.7/31.2 | 0.008, 0.009 | 1.061 |
| retain 1000,3,30000 | 3957.1/4356.1/513.3 | 0.130, 0.118 | 0.917 | 9,9 | 3964.5/4305.6/512.5 | 0.131, 0.121 | 0.944 |
| retain 10000,3,12000 | 93318.7/84995.6/638.1 | 0.005, 0.008 | 1.065 | 9,9 | 94806.6/85123.2/499.0 | 0.005, 0.006 | 1.103 |
| permit 50,10,30000 | 1068.5/1195.5/1189.1 | 1.113, 0.905 | 0.975 | 4,5 | 1125.2/1191.8/1135.4 | 1.009, 0.944 | 0.970 |
| permit 10000,5,10000 | 126171.0/126638.5/1463.6 | 0.010, 0.010 | 0.875 | 9,9 | 126736.8/131759.7/1441.5 | 0.010, 0.010 | 0.900 |
| usage 1,1,10000 | 800.6/1199.4/1192.3 | 1.000, 1.005 | 0.782 | 5,4 | 975.3/1044.4/1117.6 | 1.047, 0.778 | 0.934 |
| usage 50,3,10000 | 3363.0/2007.9/1437.3 | 0.444, 0.766 | 1.279 | 6,6 | 3412.4/1830.9/1530.0 | 0.475, 0.876 | 1.286 |
| usage 1000,3,5000 | 10267.7/6427.1/1601.6 | 0.237, 0.223 | 1.210 | 9,9 | 10055.6/6237.7/1553.6 | 0.204, 0.188 | 1.203 |
| usage 10000,3,3000 | 98562.2/87992.7/1287.9 | 0.011, 0.013 | 1.310 | 9,9 | 98237.6/88474.5/1481.2 | 0.014, 0.017 | 1.299 |
| resident_step 1,1,10000 | 2007.4/1555.5/1599.6 | 0.825, 0.995 | 0.980 | 7,5 | 1926.3/1443.9/1519.6 | 0.792, 0.771 | 0.973 |
| resident_step 10,1,10000 | 1534.1/1599.9/1613.5 | 1.069, 1.050 | 0.982 | 4,4 | 1629.7/1520.3/1520.4 | 1.089, 1.033 | 1.016 |
| resident_step 50,1,10000 | 1199.4/1168.0/1579.3 | 1.500, 1.661 | 1.000 | 3,2 | 1058.0/1083.3/1393.8 | 1.320, 1.453 | 0.973 |
| delta 1,1,20000 | 801.1/600.1/818.4 | 1.016, 1.382 | 1.051 | 3,1 | 756.3/661.1/803.1 | 1.062, 1.226 | 1.025 |
| delta 50,1,20000 | 799.6/973.0/999.6 | 1.249, 1.005 | 0.822 | 2,4 | 736.0/822.4/908.5 | 1.395, 1.070 | 0.895 |
| churn 10,0,10 | 0.0/0.0/0.0 | NA, NA | NA | 1,0 | 5595.5/5742.7/8296.5 | 1.395, 1.609 | 1.093 |
| churn 50,0,50 | 0.0/0.0/0.0 | NA, NA | NA | 0,1 | 2773.2/2798.2/4629.4 | 1.317, 1.350 | 1.032 |
| churn 1000,0,1000 | 3994.6/7850.0/3991.0 | 1.021, NA | NA | 4,8 | 3810.4/6742.3/4098.7 | 1.074, 0.944 | 0.677 |

Sparse retain n1000/k3 CPU 3.96/4.36→0.513 µs (paired .130/.118, 9/9 each), n10000/k3 93.32/85.00→0.638 µs (.00508/.00791,9/9). n1000/k0 B CPU quantized zero; wall 31.2 ns vs 3.57–4.51 µs. Permit n10000/k5 126.17/126.64→1.464 µs (.00965/.0101,9/9). Actual Store usage-event+take_changes+retain n1000/k3 10.27/6.43→1.60 µs (.237/.223,9/9) and n10000/k3 98.56/87.99→1.288 µs (.0106/.0131,9/9). No whole-app claim.

Ordinary retain n10/k1 CPU1.247/1.485 and wall1.220/1.525; dense n10/k10 CPU1.483/1.145, wall1.520/1.252, only 3/9 wins each. Resident step n50 one already-held assistant, same event IDs/output/created/row/held state: CPU1.199/1.168→1.579 µs, paired1.500/1.661 (3/9,2/9); wall1.320/1.453 (3/9,1/9), A/A median ≈1 but broad range. B above both CPU/wall5/9, below CPU1/wall0; B/geometric mean A by B position first/second/third=.983/1.242/2.144 CPU and1.030/1.302/1.701 wall. Pair3 B9.21 µs CPU retained. Delta1 B above both6/9 CPU/wall, paired1.016/1.382 CPU and1.062/1.226 wall; no index mutation in this source route. Cold churn10/50 CPU quantized, wall1.395/1.609 and1.317/1.350 (2/9 or3/9 wins each); churn1000 noisy/near neutral. Host/rotation variance and short batches prevent precise loss attribution; ordinary no-regression not established.

## Compiler-output diagnosis (read only)

A on_step_started size 0xdc5 B vs B0xe0d B. A separate transcript_mut 0x1fc B calls Sessions::entry and returns direct Transcript pointer; B inlines wrapper, calls one Sessions::entry then transcript_record 0x2ef B. B warm helper validates key/gen/slot/Option and correctly skips BTree insertion; six callee-saved push/pop vs A three, caller repeats Option discriminant at B484691 (unwrap) then adds field0x550. No second hash lookup; same slot stride0x680. Cold membership insert/removal only transitions. Retain iterator next A0x3c8 B vs B0x54d B, B BTree traversal+live key checks plausibly add dense overhead. Both apply_delta symbol0xb76; no source membership edits on delta. This is compiler output diagnostic, not proof a specific instruction explains all timing.


## Focused unchanged repeat (ns/op; 12 triples)

Same exact ELFs, input fixture, selected original case args, CPU8, rotation and phase measurement; number of triples changed from 9 to 12. Fresh parity 108/108 A and B again. 5 cases ×36 processes =180, 60 triples. All raw exit/output identities verified and every stdout/stderr hash checked. Original 648 raw/summary/parity/complete digests unchanged. Across both suites: 828 timed processes, 276 triples, 1,656 timing stdout/stderr logs plus 4 parity process logs. No run filtered or reclassified.

| Focused evidence | SHA256 |
|---|---|
| Prior required report | `f9d7a6de8638c2dde07bff8fcd8e0160e0b7105f7e36f1b3419deb3784cd0fbe` |
| Focused case selection | `b7975db5b7bb96c4a744858e78d04a8ab0bb124d490d5bcf3a98de97f2872534` |
| Focused provenance runner | `726df01d91bfc347dfc8cd526922b2c172c09ac236591e440db1e214e5609ac4` |
| Focused parity | `2f944cd87a4099912efdebc1b3102d0f1d865a9c058a573793e43cc9993d564b` |
| All 180 focused raw results | `768a3a21c046e7751ef84ba9e6105dc5a68fc38be3605bfad28d2b256356c84c` |
| Focused summary | `a6c959b763f00ba55ad0c19818b02cb138cbe8e0a1a9cdb3d0560b991c8058ee` |
| FOCUSED_REPEAT_DONE | `b93d00ceff88578c3fc93009e6ab2187a9641ec7d386c205c9b2171a97c21e75` |

| Scenario n,k,repeats | CPU A0/A1/B | CPU B/A0,B/A1 | CPU A/A | CPU wins A0,A1 | Wall A0/A1/B | Wall B/A0,B/A1 | Wall A/A |
|---|---:|---:|---:|---:|---:|---:|---:|
| resident_step 50,1,10000 | 1195.2/1200.0/1101.0 | 0.869, 0.920 | 0.704 | 9,6 | 1270.8/1141.6/1080.4 | 0.945, 1.031 | 1.026 |
| retain 10,1,200000 | 180.3/212.0/207.8 | 1.246, 0.918 | 0.740 | 3,7 | 184.0/226.5/220.2 | 1.203, 0.991 | 0.716 |
| retain 10,10,60000 | 1108.5/1157.3/1155.7 | 0.997, 1.040 | 1.034 | 6,4 | 1102.3/1171.4/1153.6 | 1.000, 1.062 | 1.008 |
| delta 1,1,20000 | 599.6/602.6/993.5 | 1.695, 1.425 | 0.862 | 1,2 | 607.7/660.4/880.3 | 1.458, 1.411 | 0.895 |
| churn 50,0,50 | 0.0/0.0/0.0 | NA, NA | NA | 1,0 | 2935.3/2811.2/3033.7 | 1.184, 1.110 | 0.966 |

Every matched triple counts B above/below both controls (strict comparisons, ties neither):

| Focused case | CPU above/below both | Wall above/below both |
|---|---:|---:|
| resident_step 50,1 | 2/5 | 4/3 |
| retain 10,1 | 4/2 | 5/2 |
| retain 10,10 | 5/3 | 5/4 |
| delta 1,1 | 9/0 | 9/1 |
| churn 50,0 | 1/0 | 6/1 |

**Ordinary failure that reproduced:** delta n=1 retains one existing assistant and appends the same 20,000 text events. Required-suite CPU B/A0=1.016, B/A1=1.382, wall1.062/1.226, B above both6/9 CPU and wall. Focused CPU599.6/602.6→993.5 ns (B/A1.695/1.425; 1/12,2/12 wins), wall607.7/660.4→880.3 ns (1.458/1.411; 1/12,3/12 wins). A/A range .262–2.036 CPU and .301–1.511 wall; despite variability B slower than both in 9/12 CPU and wall, CPU faster than both 0/12, wall 1/12. Secondary median B/geometric-mean(A0,A1) by B position first/second/third CPU1.676/1.651/1.369 and wall1.569/1.457/1.171. Adverse direction in each rotation, not a single outlier or order-specific result. Same transcript output and no membership transition in text-delta source. Magnitude/causality still not isolated, but strict ordinary gate fails.

Churn50 CPU quantized, wall only: prior paired1.317/1.350, focused1.184/1.110 (4/12,3/12 wins), six above both/one below. Smaller adverse direction with extreme A/A variability. Resident50 initially serious slowdown did not reproduce: focused CPU .869/.920 and wall .945/1.031. Dense10/k10 neutral in repeat; retain10/k1 mixed. These do not override repeated ordinary delta failure.

## Final disposition and future architecture boundary

**HOLD V3.** Sparse reduction demonstrated in synthetic accepted-phase operation, not sufficient to offset repeated ordinary content-stream regression. The added cold creation wrapper observed in compiled code is not a causal explanation for delta1: exact delta route does not create or retire membership and apply_delta symbol size is unchanged, while State struct/field offsets, neighboring code placement, allocator behavior and host variability can differ. Direct-Transcript cold-initializer V4 considered in design only; no source staged or retuned, since it would not explain the decisive delta failure. No native or broader application/performance claim.

An architecture-level future direction (not a patch): separate compact known-session records from active transcript/head-read ownership in one encapsulated sparse window store, so enumeration follows actual owning windows rather than synchronizing an extra BTreeSet of presence. The existing source stores both Option payloads inline in each Session; actual compiled slot stride 0x680 (1,664 B) in both variants, even for info-only records. At 10,000 slots that stride alone represents 16,640,000 bytes of slot array footprint, not a user count or measured RAM saving. Any dense window arena/index or boxed-window layout must preserve physical eviction order, generation validation, head-only/inflight/empty/outbox lifecycles and hot last_edited access without introducing a new map search on each delta. Actual layout and content-stream profiling first; do not assume moving ownership fixes the regression. No implementation, compile or benchmark here.

The accepted #1412 shared source remains exact; neither candidate applied to it. Both original candidates, fixture, source manifests, dependency/argv provenance, A/B ELFs and all 828 raw timing outputs preserved. No cleanup or patch count.
