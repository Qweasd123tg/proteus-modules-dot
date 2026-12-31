# Android packed archive owner V1.2.2 — HOLD, research only

**Decision:** Keep the architectural finding and exact evidence. No numbered product patch, no native acceptance, no APK or device measurement. Although a compact archive owner has a large demonstrated logical-capacity benefit and large-history operation wins, it materially regresses common short archive operations, short reads, and some dense/rewind cases. No further identical timing is justified.

## Source and scope
Android base `2bee191c3fa581e07a4e601913272ae873f3b685` (tree `c8841aad8157652819d85b57e7e2ed10a2cbd8ae`). Actual `gpui-lab/src/session.rs` blob `86eedea1` stores `Thread.rows: VecDeque<Message>` including immutable archived prefix and mutable live tail. Actual `gpui-lab/src/branding/wire.rs` blob `27aeb5cba764b0863903210a464ca96ba629069a`. Desktop producer `0e287c7d1f86ed5dc3e2bbc0a8591366e3b66ea6`, projection blob `4a13c089c15028a5f451dd2c33db54bdeb2c307d` limits history pages to 100 rows/96 KiB displayed text. Foreground archive retention may be contiguous and large; 50k rows is conditional, not measured real-session prevalence. No caps, wire, authority, Core, contracts, pins, live data or working branch changed.

Host prototype packs common fields and block-local optional columns (blocks ≤100 rows). Move owned strings without duplicating, preserve borrowed row fields, order, prepend/append/range/rewind/clear. Old physical model uses exact source reserve and prepend bulk rotate; append is modeled intake, not actual live-to-archive slide (existing full Thread already owns rows). Original logical prefetch charge `rows * size_of::<Message>() + leaf capacities` remains identical. No product integration or production UI.

## Exact phase and controls
System allocator, rustc 1.100.1 (20ddd0171), release-equivalent `opt-level=s, panic=abort, codegen-units=16`; pinned authentic serde1.0.230/uuid1.29.3 and six exact transitive compiled packages from separately verified build closure. One compiler link 3.623s, 64 clean linked/disassembly process records. CPU5 fresh child for each invocation, same ELF with old/new labels. 40 cases × nine balanced ABA/BAA/AAB triples = 1,080 timed records, 34 strict parity lines (layout + 28 shapes + four physical prepend pages + mixed mutation), 168 requested-capacity rows across active/rewind/clear, 1,137 child groups cleaned (none live before/after). Entire 253s suite completed; all output checksums, order, units, owner-policy and input leaf-capacity parity independently checked. No product-native tests executed. Native prototype cfg(test) not part of this fixture run. Actual optimized code verified old stride472 and reserve/rotate, new stride80, block split/column donation and per-row borrowed iterator calls; no DCE. Flat0/100 controls call one literal same function on both labels: noise/scope, not unimplemented integrated ordinary-path proof.

The original V1.2.1 link completed but first page parity failed before timings, 7910 vs 8050 leaf capacity. Fixture used clone for old `Vec<Message>` but original constructor owners for new; incoming 15 cloned Strings total 910 bytes capacity vs 1050 constructor bytes, plus shared existing 7000 = exact failure. V1.2.2 regenerates independently identical constructor inputs for both page/mixed mutation tests, preserves strict equality and every timed line. Original failed result, receipt, ELF retained. Corrected PAGE_PARITY 15/16/99/100 leaves 8050/8120/13930/14000 bytes. This was a fixture oracle issue, not a relaxed design check.

## Logical retained requested backing and leaf capacity, bytes
Actual host layout wire Message 472, old owner 32, HistoryCursor 56, Core 80, Block 200, packed owner 40 bytes. Counts below include allocated Vec/VecDeque slot capacity plus String capacities; do not include inline owner size, allocator rounding/metadata/pages, malloc calls, RSS, PSS or GPU. Values are append active; both directions tested exactly. Same input/retained logical count and leaf capacity in all 168 records. Clear both release all requested backing/leaf storage.

| Shape | Old active | Packed active | Difference | Backing owners old→packed | Old→packed after rewind |
|---|---:|---:|---:|---:|---:|
| plain 1 | 512 | 920 | +408 | 1→2 | 472→0 (0 rows) |
| plain 100 | 51,200 | 12,800 | −38,400 | 1→2 | 47,800→9,400 (15 rows) |
| plain 5,000 | 2,848,864 | 612,800 | −2,236,064 | 1→51 | 321,536→82,520 (628) |
| plain 50,000 | 25,658,528 | 6,102,400 | −19,556,128 (−76.2%) | 1→501 | 3,201,536→766,720 (6253) |
| tool 15 | 8,130 | 6,122 | −2,008 | 1→6 | 7,360→3,048 (4) |
| tool 100 | 54,200 | 35,000 | −19,200 | 1→6 | 48,250→12,730 (15) |
| tool 50,000 | 27,158,528 | 17,202,400 | −9,956,128 (−36.7%) | 1→2501 | 3,389,126→2,154,886 (6253) |
| mixed 5,000 | 2,895,517 | 1,166,005 | −1,729,512 | 1→351 | 327,407→152,047 (628) |
| full receiver-only 5,000 | 3,078,864 | 2,802,800 | −276,064 | 1→401 | 350,424→357,584 (+7,160, 628) |
| Unicode100 | 150,724 | 109,548 | −41,176 | 1→3 | 50,392→9,160 (15) |

Full receiver-only is deliberately dense optional fields, not current Desktop distribution. Unicode contains one 96 KiB CJK fragment page. Ordinary one-row backing grows; use old short owner if redesigning. New many backing owners are actual nonempty allocation capacities, not counts of malloc/free events.

## Timing result (all 40 cases)
Per triple A = mean(A0,A1), B = candidate; table gives median per-triple normalized A and B **ns per owner operation** for append/prepend/rewind/prepend-page; ns per visited row for iterate/range/flat (empty flat per probe). Paired % = median(B/A−1); better/worse = B strictly less/greater than **both** old values, not a significance test; A/A = median absolute old-old difference / their mean. Negative is favorable. Wall valid 9 triples for every case. CPU valid only if total CPU and wall each ≥20ms and CPU≤1.10×wall+1ms, and a ratio needs all three valid. 664/1080 invalid CPU rows, including 28 zeros (661 short, 69 over-accounted; overlap). Only 77/360 CPU triples valid, 29/40 cases no valid triple, 7 cases all 9 valid; partial CPU ratio descriptive, not acceptance proof. No fake CPU ratios or outlier removal.

| Shape/rows | phase | Rounds | Wall ns; paired %, better/worse, n; A/A | CPU ns; paired %, better/worse, n; A/A |
|---|---|---:|---|---|
| plain 0 | flat | 2000000 | 3.327→3.137; -4.2%; 3/1 of 9; A/A 9.4% | invalid |
| plain 100 | flat | 20000 | 2.090→1.996; -2.9%; 3/1 of 9; A/A 9.2% | invalid |
| plain 0 | append | 50000 | 26.067→30.120; +15.5%; 2/6 of 9; A/A 11.0% | invalid |
| plain 1 | append | 30000 | 356.473→480.702; +39.6%; 0/7 of 9; A/A 12.4% | invalid |
| plain 1 | prepend | 30000 | 409.624→502.316; +29.2%; 0/8 of 9; A/A 5.4% | invalid |
| plain 100 | append | 512 | 8392.411→10166.377; +17.9%; 0/6 of 9; A/A 8.9% | invalid |
| plain 100 | prepend | 512 | 10713.710→17288.404; +65.3%; 0/8 of 9; A/A 20.5% | invalid |
| plain 100 | iterate | 20000 | 2.196→5.168; +134.6%; 0/9 of 9; A/A 9.1% | invalid |
| plain 100 | range | 20000 | 7.644→18.922; +154.8%; 0/9 of 9; A/A 12.2% | invalid |
| plain 100 | rewind | 512 | 7010.125→2988.793; -52.2%; 9/0 of 9; A/A 6.8% | invalid |
| tool 15 | append | 3000 | 1195.803→3297.458; +168.2%; 0/9 of 9; A/A 7.0% | invalid |
| tool 100 | append | 512 | 9019.627→16564.248; +83.8%; 0/8 of 9; A/A 14.3% | invalid |
| tool 100 | iterate | 20000 | 2.174→5.182; +136.5%; 0/9 of 9; A/A 3.7% | invalid |
| tool 100 | range | 20000 | 8.764→17.694; +101.9%; 0/9 of 9; A/A 6.2% | invalid |
| tool 15 | prepend-page | 1000 | 19722.171→3719.567; -81.5%; 9/0 of 9; A/A 12.3% | invalid |
| tool 16 | prepend-page | 1000 | 19204.850→4119.083; -78.5%; 9/0 of 9; A/A 8.6% | invalid |
| tool 99 | prepend-page | 800 | 46421.107→21420.905; -51.9%; 9/0 of 9; A/A 9.7% | invalid |
| tool 100 | prepend-page | 800 | 50709.010→21486.153; -56.3%; 9/0 of 9; A/A 16.1% | invalid |
| plain 5000 | append | 20 | 1516049.900→498672.350; -67.4%; 9/0 of 9; A/A 7.6% | 1700148.100→1298771.450; -23.6%; 1/0 of 1; A/A 11.8% |
| plain 5000 | prepend | 20 | 1937617.675→894976.550; -55.7%; 9/0 of 9; A/A 6.8% | invalid |
| plain 5000 | iterate | 300 | 8.914→5.638; -37.6%; 9/0 of 9; A/A 6.8% | invalid |
| plain 5000 | range | 30000 | 21.705→20.675; -7.6%; 6/2 of 9; A/A 7.1% | 21.877→20.829; -10.1%; 5/3 of 9; A/A 9.5% |
| plain 5000 | rewind | 20 | 556993.100→270242.900; -50.5%; 9/0 of 9; A/A 7.5% | invalid |
| plain 50000 | append | 3 | 17674786.833→4795206.667; -74.9%; 9/0 of 9; A/A 33.2% | invalid |
| plain 50000 | prepend | 3 | 50820278.000→8539269.667; -83.4%; 9/0 of 9; A/A 19.0% | 50683385.333→7999894.000; -84.2%; 9/0 of 9; A/A 19.9% |
| plain 50000 | iterate | 30 | 18.736→9.857; -51.0%; 9/0 of 9; A/A 9.2% | invalid |
| plain 50000 | range | 30000 | 24.028→21.363; -15.6%; 8/0 of 9; A/A 8.4% | 23.962→20.827; -21.2%; 7/0 of 9; A/A 9.5% |
| plain 50000 | rewind | 3 | 4851689.667→2489472.333; -48.4%; 9/0 of 9; A/A 10.9% | invalid |
| tool 50000 | append | 3 | 14875619.833→7639674.000; -43.1%; 9/0 of 9; A/A 18.6% | 15331504.917→8000335.833; -42.7%; 8/0 of 8; A/A 13.1% |
| tool 50000 | prepend | 3 | 49390878.667→11736221.667; -77.9%; 9/0 of 9; A/A 8.4% | 49368578.500→12003049.667; -77.5%; 9/0 of 9; A/A 8.3% |
| tool 50000 | iterate | 30 | 18.041→13.960; -21.2%; 8/0 of 9; A/A 14.0% | 19.309→13.590; -25.7%; 3/0 of 4; A/A 34.2% |
| tool 50000 | range | 30000 | 28.384→32.034; +3.5%; 1/5 of 9; A/A 7.8% | 29.166→31.306; +0.8%; 1/4 of 9; A/A 7.4% |
| tool 50000 | rewind | 3 | 5710012.833→7565078.667; +29.0%; 0/9 of 9; A/A 8.9% | invalid |
| mixed 5000 | iterate | 300 | 9.597→5.428; -41.9%; 9/0 of 9; A/A 15.6% | invalid |
| mixed 5000 | range | 30000 | 25.585→24.279; -8.5%; 6/1 of 9; A/A 10.0% | 25.004→24.999; -8.3%; 4/4 of 9; A/A 8.1% |
| full 5000 | append | 16 | 1561419.375→985401.188; -37.9%; 8/0 of 9; A/A 11.6% | 3509564.750→1250516.313; -64.4%; 0/0 of 1; A/A 128.8% |
| full 5000 | range | 30000 | 30.352→37.880; +28.4%; 0/6 of 9; A/A 14.3% | 30.176→37.505; +26.1%; 0/6 of 9; A/A 15.4% |
| full 5000 | rewind | 16 | 779252.688→1403243.500; +75.0%; 0/9 of 9; A/A 10.5% | invalid |
| unicode 100 | append | 256 | 32462.238→11198.773; -65.5%; 8/1 of 9; A/A 4.6% | invalid |
| unicode 100 | range | 20000 | 7.482→18.401; +145.0%; 0/9 of 9; A/A 1.9% | invalid |

Large phase-local wins: plain 50k prepend 50.82→8.54ms per operation wall (paired −83.4%, 9/9), valid CPU 50.68→8.00ms (−84.2%, 9/9); tool 50k prepend 49.39→11.74ms wall (−77.9%, 9/9), valid CPU 49.37→12.00ms (−77.5%); tool 50k append 15.33→8.00ms valid CPU (−42.7%, 8/8 valid). Plain 50k bounded range valid CPU 23.96→20.83ns/row (−21.2%, 7/9 better than both). Short genuine physical prepend into existing100 rows −52% to −81% wall, all pairs favorable. Large scans have locality benefits despite slower per-row iterator.

Rejection: one-row append +39.6% wall, prepend +29.2%; plain100 append +17.9%, prepend +65.3%, iterate +134.6%, range +154.8%; tool15 append +168.2%, tool100 append +83.8%, iterate +136.5%, range +101.9%; Unicode100 range +145% all 9 pairs adverse. Tool50k rewind +29.0% wall 9/9 adverse, full receiver-only5k range +26.1% valid CPU and rewind +75% wall (9/9 adverse). These exceed ordinary control noise materially. No aggregate speedup/world/app claim. No repeat can rescue those clearly adverse branches under strict ordinary gate.

## Durable evidence identities
Files are phase-local labels; no private absolute path in this report. Complete raw CSV/metrics/parity/manifest can be published unchanged as exact files from corrected result folder. Build receipt contains environment paths; keep original private or sanitize derived copy with original SHA noted. Source prototype and fixture are research artifacts, not product patch.

| File | bytes | SHA-256 |
|---|---:|---|
| packed_archive.rs | 27,293 | 5bdc4e335f88a71b7ffdfd58e490c096fe8c6221255e36e258b4403fc9352b15 |
| old_phase.rs | 3,922 | cc2c2db62b63933ccbd13f2128b493698a0e7d404532c693b768ed53b4d2753f |
| wire.rs | 13,567 | fc64543cbb12c240b833eaba185a31eab10e31dd32cb54e8f9ff9288b9649871 |
| prefetch-source.rs | 28,267 | 9ad7779818135dbfb2ef9b0a2a7982ada7ca365ca3e6c133813d0e241767ec87 |
| fixture.rs (corrected) | 21,505 | 57d8663d591677e5a9333aba350bdb74b4f14b25db8f37db07d1517987a0948b |
| phase_supervision.py | 5,438 | 537ecf995264b83c18c58e92bcff0090811a82622eec13eb12ea96e1f07f479a |
| guarded-build.py | 14,259 | 177d09e06f3f61b786406b08f9e711d07a2b02c5d7930a30d86ecb0e6245fbf7 |
| run.py | 20,446 | bb0d2bda3d7d4c09933802404fbdcf1d4bc6637ed3cb48da1bdcdf44ee896285 |
| fixture-system | 4,604,664 | c6dd561dacccd9e4b6b61f9f6bbf6ac85d098894130c0db75f9d1c547e23839a |
| build-receipt.json | 87,425 | 87d1ecd26d1dd4242e42e37f916364fc70199db9f4b4a6edb55183b47547e454 |
| symbols.txt | 148,857 | f1a1c3af4b2a50254c571203739bec8a8a1e23e5c426d4c04a5d5b34b54c0e86 |
| disassembly.txt | 328,524 | 2c92a863fe99af4183e0f29ad7366c092b36b3a91e9c54c4e8902aa2cf464454 |
| results-primary/manifest.json | 5,752 | 4b5482cae8ac7f9029d30312b23eac986f977082299ce345c15dc32359426c7f |
| results-primary/raw.csv | 73,651 | dfd665286b983bb0ad29adc9c8a8df46955a38b0a289ee5a01dc89df5bcc0e94 |
| results-primary/logical-capacity.csv | 12,385 | fb86137ce6d15c94b70bba9ec78fceaf954bb072215b83aea188c987fe7ba292 |
| results-primary/parity.log | 1,232 | 86aef545403b2f18412760c605d05314864f14cf1826e2526de74743012f3d5b |
| predecessor V1.2.1 failed-invocation.json (private original) | 2,761 | 9449e47dbefc1e30165bc3cb6403535aa796fa850ad096a878dace630fe33ef5 |

Pinned dependency closure: prior OlderFooter actual build receipt `aad485382b616f01b09e382a98fed3210f0ba1d6fe8f3b0d684dbb925f298f4b`, generated fixture lock `e3a2547be34dd8cbcaa860194700d3ed747a384f7b6750326a895ae6116c1e86`, vendor manifest `300b615b6721169f6b2be1e2f0b07370944524d9263f155be3005ffb83d7e1a4`; all 15 actual dependency files verified. Prior failed ELF `142d2e9fcc0a8b56b9b862ea397df2fd95f5a68641375229e7b6b3a649b61484`, prior receipt `89c1b85ac83005a16fcbb249a5e51be6fa83a94435535675b4b6c1a77887ed2b`.

## Next source-only architecture study
A simple genuine flat short-history owner with a bounded one-time transition at an existing large-history policy boundary, plus block-level fold/rfold specialization (no per-row segment dispatch), may preserve large-history memory/CPU gains without ordinary constructor and lookup costs. Rewind/dense receiver/transition costs need exact separate full controls; no threshold tuning against noise. Keep actual large archive logical policy, contiguous authority, all retained row values, native P08 reading-position, S15 delayed splice and T16 401-line copy semantics; product integration unimplemented. No count.
