# Android PendingPrompts V2 / c36a2bc — isolated V4 measurement HOLD

Disposition: **HOLD under strict ordinary-path gate; do not count/publish as an accepted patch or start native tests yet.** Retained process anonymous memory is a real phase-local win for wide queues. Ordinary active-empty phase is directional slower, 0/1 Thread storage increases slightly, and CPU for the wide rows is too short for this scheduler counter. These are legal synthetic predecoded snapshot fixtures on a host, not Android device, parser, wire, FPS, session switch, or whole-application gains. Absolute ordinary wall overhead is tens of ns per watch update, not a claim of user-visible slowdown; 130ms producer cadence makes it tiny. Conservative architecture gate still fails in this variant.

## Identity and validation

- Latest Android base `c36a2bc1579b06b2d31ff776bbc6baff9fd39997`; clean candidate SHA256 `3d045568c5898d239ccc05ae48de15d122845af2b66367b6c584c9db56d727c1` (32 unique hunks forward/reverse, 6 product paths; no actual app branch change). Latest wire `fc64543cbb12c240b833eaba185a31eab10e31dd32cb54e8f9ff9288b9649871`, pins unchanged.
- Exact source-linked V4 fixture `93f7b0c62ee9ad34086555a3c79acbe11349bc3885261acde9620068f72888b6`, build `bf427cdef670796a1a182a19a6588c72500648d00da853e071834aba184e28d5`, memory runner `53ffbbaaa2d9f3dafe7cd899759f0e783aa709aa71acd96217c9de3d594e13f0`. Initial link failed missing extracted production Message::heap_bytes only (both old/new); final build adds exact unchanged impl module, not stub. No product changes between variants.
- Same-image System ELF `f70c7fc9977b15b1411eb5b8a02e891d96422983353efd535d975d4dd2addd6f` (4,901,744 B), separate Counting ELF `bd02688d9a72139de244fabbea343eba1be72745b4a1b5ada2224d679cb29f3f` (4,880,072 B), both exact independently rehashed. Host rustc1.100.1 -O and existing pinned host debug-profile deps; not release APK. Actual System link 20.42s/sample scratch delta5,492,736B; Counting18.47s/5,079,040B; both guards PASS.
- Dual artifact parity exact output SHA `8acfb02244abf7bfeb301b17a786c7e9bee2b335f9bbf090faaa7deaf8a1ef40`: all 8 legal cases exact repeated replace result, count/first/request ID/rows/chat/idle/thinking and hidden owner assertions; new wire tail requests empty. Wire preflight sizes 116 / 117 / 319 / 36,796 / 36,998 / 86,022 / 430,611 / 1,612,081 B, all within 4MiB. Full parser, Inbox, Progress, Completion and transport unchanged, not measured.
- System timing raw SHA `c600793e0321418685dddc02891163b85d8486301d3fed133bbe39fa4599b995` 72/72 lines; Counting `38a05b107ca3c4d79894ad50afb406ec0d3133046ebd3cc8eca386938cddc702` 8/8 lines; fresh process memory `2ac060ab9908a436e7d7e30f2f6e25dc00c20812874d40208fef7f1b82297a8d` 108/108 lines (54 processes). All hashes independently verified. No rejected or filtered samples.

## Timing

Eight cases, nine balanced A/B/A2 triplets each (3 ABA, 3 BAA, 3 AAB). Timed adopt already-prepared exact snapshots, replacement/destruction and digest, not input cloning/parser/network. CPU via /proc/thread-self/schedstat; wall via Instant. A0/B/A2 columns are absolute separate medians per replacement; paired ratio median B/((A0+A2)/2) and A/A noise median abs(A0−A2)/((A0+A2)/2). Wins B<old center; above both B>max(A0,A2). Separate medians need not equal paired ratio. 

| Case | n per arm | CPU A0 / B / A2 | Paired B/A | Wins | Above both | A/A noise |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| idle-empty | 65536 | 122.11ns / 181.07ns / 133.40ns | 0.871 | 6/9 | 1/9 | 66.86% |
| active-empty | 65536 | 237.79ns / 309.48ns / 244.78ns | 1.356 | 3/9 | 5/9 | 4.01% |
| one-small | 32768 | 383.01ns / 503.72ns / 368.10ns | 1.131 | 1/9 | 5/9 | 27.32% |
| no-prompt-live | 512 | 15.624µs / 15.634µs / 24.361µs | 0.712 | 6/9 | 2/9 | 6.58% |
| one-small-live | 512 | 23.432µs / 15.646µs / 15.628µs | 0.804 | 7/9 | 2/9 | 43.87% |
| one-wide-live | 256 | 28.148µs / 15.633µs / 15.695µs | 0.984 | 5/9 | 1/9 | 57.35% |
| eight-wide-live | 64 | 0.00ns / 0.00ns / 62.365µs | NA (quantized) | NA | NA | NA |
| thirtytwo-wide-live | 16 | 0.00ns / 0.00ns / 0.00ns | NA (quantized) | NA | NA | NA |

| Case | Wall A0 / B / A2 | Paired B/A | Wins | Above both | A/A noise |
| --- | --- | ---: | ---: | ---: | ---: |
| idle-empty | 153.09ns / 183.94ns / 162.74ns | 0.995 | 5/9 | 3/9 | 30.31% |
| active-empty | 248.69ns / 335.18ns / 267.07ns | 1.511 | 3/9 | 6/9 | 9.74% |
| one-small | 421.74ns / 503.26ns / 387.01ns | 1.120 | 2/9 | 6/9 | 17.06% |
| no-prompt-live | 17.641µs / 17.359µs / 17.791µs | 0.867 | 5/9 | 4/9 | 13.71% |
| one-small-live | 21.341µs / 17.044µs / 16.667µs | 0.828 | 7/9 | 1/9 | 45.57% |
| one-wide-live | 25.172µs / 14.745µs / 22.355µs | 0.745 | 8/9 | 0/9 | 60.74% |
| eight-wide-live | 12.895µs / 12.522µs / 12.650µs | 0.823 | 7/9 | 2/9 | 9.84% |
| thirtytwo-wide-live | 11.276µs / 10.805µs / 10.987µs | 0.965 | 7/9 | 2/9 | 10.85% |

Active empty's wall paired +51.06% (3/9 wins, 6/9 above both, A/A9.74%), CPU +35.59% (3/9, 5/9, A/A4.01%). Absolute B median335ns vs old paired-center268ns. One small wall +12.03% 2/9 wins, 6 above both; CPU +13.12% 1/9 wins, 5 above both, noisy A/A 17.06%/27.32%. Idle empty and 64-row no/one prompt controls generally neutral or win but noisy. Eight/32-wide wall paired −17.68%/−3.48%, both 7/9, not a robust large speedup. CPU counters quantized: 8-wide 19/27 values zero, only 5 valid old-center denominators; 32-wide 26/27 values zero, no valid denominator; never infer zero CPU/infinite speed. One-wide CPU has one zero value and A/A57%. Final ordinary gate not established.

## Requested live bytes (separate Counting allocator)

| Case | Prepared A=B (B) | Old retained (B) | New retained (B) | Retained saved (B) | Raw prompt saved (B) |
| --- | ---: | ---: | ---: | ---: | ---: |
| idle-empty | 19 | 19 | 19 | 0 | 0 |
| active-empty | 22 | 22 | 22 | 0 | 0 |
| one-small | 375 | 375 | 295 | 80 | 0 |
| no-prompt-live | 63510 | 63510 | 63510 | 0 | 0 |
| one-small-live | 63863 | 63863 | 63783 | 80 | 0 |
| one-wide-live | 161911 | 161911 | 161831 | 80 | 0 |
| eight-wide-live | 850718 | 850718 | 161831 | 688887 | 344169 |
| thirtytwo-wide-live | 3212342 | 3212342 | 161831 | 3050511 | 1524199 |

After drop all 8 cases zero requested-live delta exactly in both variants. Thread `size_of` 1264→1352 B (+88 B, 6.96%). No-prompt cases have identical heap and +88 inline; one prompt saves only 80-byte Vec slot while inline +88, net +8 B logical requested+inline. Wide8/32 requested-live decrease688,887/3,050,511 B includes synthetic format! detail capacity slack (prepared raw detail exactly 48KiB, but formatting may grow allocation; not a real parsed snapshot allocator high-water). Conservative raw logical prompts decrease344,169/1,524,199 B. Same first/count preserved; hidden full prompt fields were already decoded, not dropped from wire or Inbox. Requested memory is allocator requested allocation, not PSS, HWM, or app heap.

## Fresh process resident phase

54 processes, 9 balanced triplets per wide queue case. Both variants input predecoded and fixed scratch/default Thread prepared before before-sample; after adoption active-sample retains Thread; drop-sample after dropping owner, no forced trim. `/proc/self/smaps_rollup` Pss_Anon medians, KiB:

| Case | Old before / active / dropped | New before / active / dropped | Paired active B−A (range) | Paired active−before B−A |
| --- | --- | --- | --- | --- |
| eight-wide-live | 668/668/268 | 668/352/268 | -316 (-318…-312), 9/9 | -316 exactly 9/9 |
| thirtytwo-wide-live | 1920/1920/288 | 1920/360/288 | -1560 (-1564…-1556), 9/9 | -1560 exactly 9/9 |

Old/new before and after-drop paired median difference 0 KiB; active−before differs by exactly −316 KiB (8) and −1560 KiB (32) all9. Drop−before paired difference exactly 0. This is real host process phase resident anonymous memory saving; not a peak claim. VmHWM medians old/new before/active/drop wide8 1854/1854/1746 vs1864/1768/1768, wide32 3102/3102/3012 vs3108/3028/3028 KiB. **VmHWM is nonmonotonic in 53/54 processes** (8 old18/new9,32 old17/new9); cannot interpret these readings as trustworthy high-water/peak improvement. Raw values retained.

## Decision

Distinct future architecture if authorized: keep first prompt in original existing Vec for 0/1 (literal old path), exact count separately, retire hidden payload only when >1, preserving typed accessor boundary and clear/reopen semantics. This would avoid adding inline Option<Prompt> (88B overhead); no guarantee on next implementation performance, re-review actual producer/call-sites and measure. No native build or device claimed. Current V2 rejected as measured; do not count as accepted.
