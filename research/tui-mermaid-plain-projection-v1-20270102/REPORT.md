# Proteus TUI Mermaid — direct plain-line projection (V1)

**Status: isolated phase GO; native integration HOLD; no accepted DOT number.** This independent candidate removes styled-run construction solely when a caller requests plain text. It does not change styled rendering, visible text or order, plugin interfaces, runtime boundaries, agent/tool behavior or access controls.

## Source and composition

Repository: Proteus-harness/Proteus-tui  
Base SHA: `27ce6da4fce8441bf6b4a56fea8926b9773da2f7`  
Applicable `packages/cli-rs/AGENTS.md` Git blob: `e70a46b3e8907b472a6594868efb447192146d12`  
Only changed source: `packages/cli-rs/crates/mermaid/src/core/text.rs`, original Git blob `637891f4838cf29da42878106d72819bad1e53b6`.

- Independent diff against base: 2,881 bytes, 2 hunks, SHA-256 `6592d9b724eb7891c429efe773667cdde77f4523f4bc173bbfac0441764fcb32`.
- Prior count-only candidate (#3265) SHA-256 `17679064f88f20d21f9870f234796d24b77996b601bb55ed290945b6e96b19f3`. If composing, apply it first, then the separate rebased plain-projection delta (2,881 bytes, SHA-256 `23f357e4973cbfcb3af86991aa9b52f63739bbb0bcceca84ccd8bced4b371ada`). Both independent and count-first delta verified strictly forward and reverse against their exact respective source; the original Git blob identity checked. Opposite order is not presumed because the count candidate includes the original split_lines line as context.
- No dependency or pin changes, no new state, no unsafe product code. The count-only change remains independent; no benefit is counted again for its five call sites.

Previously `split_lines` parsed every line into styled runs, allocated each run and the concatenated text, then discarded run information. Now the same compiled BREAK regex splits lines, the same trim runs before style removal, and the same EMPHASIS regex `find_iter` yields the original whole match sequence. Only verbatim slices before/between/after matches are appended. With no match, the trimmed source goes directly into an owned String. Style state never affected the original concatenated text; the actual `parse_lines` styled path remains unchanged.

A naive `replace_all(..., "")` was deliberately rejected: the exact regex 1.13.1 archive SHA-256 `f020237b6c8eed93db2e2cb53c00c60a8e1bc73da7d073199a1180401450218d`, source `src/regex/string.rs` SHA-256 `93bcceb4b9fb1f6240c792fd81eeb53f82624cc5cb16401cbaec96e69753fd85`, reserves the whole raw input length when any match exists, including the no-expansion path. The candidate grows for visible text only and does not retain markup-sized capacity. No-match capacity uses direct to_owned, not an intermediate buffer.

## Exact caller audit

All 32 Mermaid source files and all 301 CLI/TUI Rust source/test and Mermaid test files examined at exact base HEAD, no failed fetch. No direct external/native test consumer of split_lines. Workspace consumers CLI and TUI only register the plugin (CLI main Git blob `243d28f1a76325414ac390c3b63845821a297f24`; TUI synthetic test registration only). There are **20 baseline split_lines use expressions; 15 remain text-only after the five separate count-only replacements**.

| Remaining path under Mermaid src | Base line(s) | Use | Git blob |
|---|---|---|---|
| core/text.rs | 78, 88 | Label width, text box retained plain lines | `637891f4838cf29da42878106d72819bad1e53b6` |
| flowchart/labels.rs | 116, 123 | Pad plain edge/label lines | `d6cc13e92ead884402a960baa62303475654963c` |
| flowchart/layout.rs | 942, 967 | Frame/label-slot width and height | `0ddab484b6060e49f4ef6293f8f8124a40bad316` |
| flowchart/routing.rs | 69 | Title bounds width/height | `53b40185aa294439cb144787f781fd83769e3791` |
| state/layout.rs | 266 | Note lines, existing additional trim | `9db79357f7cb43c931e6a49e56c14f452ca84af4` |
| state/parser.rs | 114 | Decode then note plain lines | `151d40364dff73626860bc0cb138635d320ea429` |
| state/routing.rs | 26 | LabelMetrics plain strings/dimensions | `321cd324bbb193501dab6fefa32f867a858d276a` |
| timeline.rs | 149, 155, 156, 166, 193 | Section/period/event/title lines, dimensions, grid text | `f994beaffaca4f0578f343a031e24ce5ccbb2525` |

Excluded count-only calls: flowchart/layout.rs base lines 349, 370, 375, 1238 and flowchart/routing.rs line 175 (handled by #3265). Native styled drawing stays on parse_lines in flowchart/drawing.rs lines 127,144,158, Git blob `a0d72ad89321aa3cd5000fcabe50a6f67124085a`. Existing style-state test remains untouched.

Stock Mermaid fenced presentation retains unchanged code/effective width/palette. Changed source, palette or effective width re-renders; effective width cap120, canvas cap250,000 cells, flowchart parser line cap10,000 bytes. A 64-label visual sequence is plausible but not a measured full native render; 256 retained labels are a synthetic stress shape. Sequential fixture shapes model one text projection consumed/dropped at a time; retained shapes model the plain text ownership needed by layout such as timeline period/event lists. Full render contribution or frequency is not measured.

## Reproducibility and identities

Rust/Cargo 1.100.1, same five exact default-regex packages from workspace lock `46fdecb3d006924ea0fcb45959d1f5a05b46bff5`: regex 1.13.1, regex-automata 0.4.18, regex-syntax 0.8.11, aho-corasick 1.1.5, memchr 2.8.3. All five archives and sparse index version/checksums rechecked, no substitute dependency. One isolated package, two separately linked release binaries, locked offline build succeeded.

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| Exact old source extraction | 1,956 | `2930cdfbee65bcff18d9decf8fcb97350d3790ff771002404f14537ffe5fcb52` |
| Exact candidate extraction | 2,616 | `222026174b89a586352d0508a0f1649fd06d89c388d609652d442a1e84c65d83` |
| Fixture Cargo.toml | 256 | `a94dd851a57203fe1abb7aba944a1ca51962e032f0e8ebc55a1ebed1ef1511f0` |
| Fixture Cargo.lock | 1,360 | `991d4e9d6e0160b96c2ddd7ecfcd14872505c0e8228efa0dbc6c8a88a0cb11f3` |
| Fixture common.rs | 9,814 | `4441f18204e53fc3656abd8eaeaeece8a16372a25028be3fcdc82d82cc664140` |
| Fixture timing.rs | 355 | `d2afa4d779b10ab549298f64f56962f0e6c6c40fab392105ca4c11efcd1c77f1` |
| Fixture counting.rs | 3,759 | `9aa80dc39406ff4f0cdf0ba9131a569ab22ab5e6f0bc0f568244a6d020657667` |
| Build argv | 233 | `ec82957afc9ea45e30b561a3d66939b53bed15480ce52562b5e7d8b5bbc61894` |
| Build stderr (normal progress) | 368 | `3355849c465bb3eeec1e888a529e7bc798dd7a4d161d82f6488c3ebd2d7b8e3c` |
| Timing ELF (System allocator) | 2,854,360 | `4b0759f9da63101d59e2f9f854c1086241f7effec101e5a958b8dc593ca48b9d` |
| Counting ELF (fixture-only allocator) | 2,853,496 | `df82b077536adb8437008a1399b74defcf3180f45ee5b0b3cc7f019dfe8f6301` |
| Each verify stdout (byte-identical) | 708 | `8ef3c57cef288a643fefdd209da5f234d849eb2936af01b2ed6a534f4f0c76bc` |
| Frozen runner source | 19,564 | `eaaa669156f26c00cd46243b8669d3052d4283ed95b160ef45681fd1325fce58` |
| Timing raw stdout | 115,512 | `ac778cd6919b65906b2f3cad35d7ae4137bacf682299893afa8fcf0a2782d247` |
| Counting raw stdout | 45,951 | `fdc0e6eb5d5eb6f0b0570ee512cde4ad6949c83c604ec4f7651d3d38dcfb1c33` |

Build stdout and both verify/timing/counting stderr empty, SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`. Both verify runs exit0; 4 explicit expected outputs, 8,000 composed exact text/order comparisons, dense/no-match capacity witness and 18 scenario labels/lines/text bytes/reps/retention flags. The 19-line proofs were compared byte-identically to independently constructed expected content. Both timing/counting runs exit0 on CPU5, total 630 independently verified data rows (486 timings +144 allocations) plus two COMPLETE records. Exact source/build/ELF/archive/index/verify identities rechecked.

## Timing — isolated text projection only

Nine balanced A0/A1/B triples per case; A0/A1 independent identical original processes. Both regex paths warmed before measurement; actual owned result passed through black_box and dropped. CPU is actual child-process CPU time including small handshake overhead; wall is fixture inner loop. Median A is median of A0/A1 pair means; paired changes are medians of nine per-pair B/A differences, not ratios of displayed marginal medians. A/A is median absolute baseline spread relative to pair mean. “Outside” = B faster than both / slower than both.

| Scenario | CPU A→B ns/batch | CPU paired | CPU A/A | CPU outside | Wall A→B ns/batch | Wall paired | Wall A/A | Wall outside |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| empty_batch | 3.2→2.9 | −9.03% | 11.01% | 3/2 | 3.1→2.8 | −8.96% | 12.27% | 3/1 |
| empty_label | 102.4→57.6 | −45.56% | 5.52% | 9/0 | 101.0→56.8 | −45.91% | 5.66% | 9/0 |
| plain_short | 358.7→177.0 | −40.48% | 5.06% | 8/1 | 357.8→176.1 | −40.81% | 5.07% | 8/1 |
| styled_short | 605.1→349.1 | −44.67% | 5.43% | 8/1 | 604.8→347.0 | −44.78% | 5.03% | 8/1 |
| two_lines | 478.8→314.1 | −34.08% | 17.13% | 6/1 | 477.3→312.1 | −34.22% | 17.21% | 6/1 |
| unicode_short | 772.6→378.1 | −52.09% | 9.51% | 9/0 | 771.1→376.2 | −52.19% | 9.54% | 9/0 |
| malformed_short | 864.1→541.6 | −39.32% | 5.34% | 9/0 | 862.6→538.9 | −39.18% | 5.46% | 9/0 |
| nested_short | 1203.3→731.7 | −44.77% | 7.61% | 9/0 | 1199.9→728.1 | −44.84% | 7.07% | 9/0 |
| plain_64_seq | 60360.9→31968.3 | −46.26% | 22.02% | 9/0 | 60225.5→31726.3 | −46.64% | 21.47% | 9/0 |
| styled_64_seq | 150904.5→76836.5 | −45.90% | 6.55% | 9/0 | 150607.5→76340.1 | −46.14% | 6.15% | 9/0 |
| styled_64_retained | 164439.0→83054.2 | −50.98% | 14.14% | 9/0 | 163750.7→83003.4 | −51.14% | 14.18% | 9/0 |
| plain_256_retained | 301152.5→164797.6 | −39.85% | 11.45% | 8/0 | 297763.2→161724.6 | −40.25% | 11.65% | 8/0 |
| styled_256_retained | 637616.7→351688.1 | −44.84% | 3.71% | 9/0 | 639706.5→347951.6 | −45.61% | 5.00% | 9/0 |
| dense_markup | 342466.5→167671.8 | −50.45% | 11.97% | 8/1 | 341617.5→166196.6 | −50.65% | 12.03% | 8/1 |
| all_markup | 347635.8→168647.5 | −52.43% | 9.18% | 9/0 | 347001.5→167741.3 | −52.62% | 9.57% | 9/0 |
| dense_256_lines | 158358.9→76128.3 | −52.55% | 4.40% | 9/0 | 157891.4→75701.2 | −52.77% | 4.40% | 9/0 |
| long_plain | 740.8→439.5 | −30.87% | 14.36% | 7/1 | 712.2→416.2 | −33.11% | 16.15% | 7/1 |
| long_styled | 1242.2→707.0 | −43.05% | 19.64% | 9/0 | 1208.4→681.3 | −43.59% | 20.58% | 9/0 |

Ordinary no-label control does not execute the projection, is noisy (CPU paired wins 6/9, wall 8/9; extreme adverse pairs +69.5% CPU/+71.9% wall). Do not claim a zero-work gain. Plain short, styled short and two-line controls each win 8/9 on both metrics, with isolated adverse pairs up to +26.2/+23.0%, +4.8/+4.5%, +37.2/+37.7% CPU/wall respectively. Dense markup and long plain also have one adverse pair each (+18.7/+19.1%, +25.4/+24.8%). No stable material adverse ordinary or long control under per-case gates. Remaining nonempty cases win 9/9 paired. The paired improvement in nonempty CPU cases is 31–53%, not full-render speedup.

## Requested allocation, held result and capacities

Separate Counting ELF, four AB/BA-balanced independent pairs per scenario. All four pairs reproduce the exact same values in every column. Counting is activated only after prepared input and both regex paths warm. Allocation requests include successful alloc, alloc_zeroed and realloc (requested size); cumulative bytes and logical live requested bytes are not RSS or PSS. Peak and held are above the equal prepared A/B baseline. Held is the maximum logical live snapshot while each one-label result is owned in sequential cases, or the whole output owned in retained cases. The sum of sequential string capacities/row slots is aggregate, not simultaneously held. Both A/B return to the exact prepared baseline after drop in **every one of the 72 pairs**.

| Case | Requests A→B | Cumulative requested B A→B | Extra peak B A→B | Held extra B A→B | String cap B A→B | Row Vec slots A→B | Outer slots A→B | Equal base B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| empty_batch | 0→0 | 0→0 | 0→0 | 0→0 | 0→0 | 0→0 | 0→0 | 774 |
| empty_label | 2→1 | 240→96 | 192→96 | 192→96 | 0→0 | 8→4 | 0→0 | 45,674 |
| plain_short | 5→2 | 386→105 | 338→105 | 201→105 | 9→9 | 8→4 | 0→0 | 45,815 |
| styled_short | 9→2 | 484→105 | 338→105 | 201→105 | 9→9 | 8→4 | 0→0 | 60,425 |
| two_lines | 9→3 | 575→111 | 479→111 | 208→111 | 16→15 | 8→4 | 0→0 | 53,469 |
| unicode_short | 13→3 | 667→106 | 473→106 | 208→106 | 16→10 | 8→4 | 0→0 | 66,957 |
| malformed_short | 11→2 | 556→116 | 360→116 | 212→116 | 20→20 | 8→4 | 0→0 | 61,139 |
| nested_short | 16→3 | 624→130 | 372→122 | 218→122 | 26→26 | 8→4 | 0→0 | 60,453 |
| plain_64_seq | 1088→320 | 77,312→16,128 | 1016→252 | 348→252 | 9984→9984 | 512→256 | 0→0 | 66,099 |
| styled_64_seq | 2112→320 | 102,400→16,128 | 1074→252 | 348→252 | 9984→9984 | 512→256 | 0→0 | 81,242 |
| styled_64_retained | 2113→321 | 103,936→17,664 | 24,534→17,664 | 23,808→17,664 | 9984→9984 | 512→256 | 64→64 | 81,247 |
| plain_256_retained | 4353→1281 | 315,392→70,656 | 95,900→70,656 | 95,232→70,656 | 39,936→39,936 | 2048→1024 | 256→256 | 104,121 |
| styled_256_retained | 8449→1281 | 415,744→70,656 | 95,958→70,656 | 95,232→70,656 | 39,936→39,936 | 2048→1024 | 256→256 | 124,640 |
| dense_markup | 4101→2 | 100,729→104 | 329→104 | 200→104 | 8→8 | 8→4 | 0→0 | 74,745 |
| all_markup | 4098→1 | 100,592→96 | 192→96 | 192→96 | 0→0 | 8→4 | 0→0 | 67,575 |
| dense_256_lines | 2055→263 | 96,832→14,240 | 47,449→8192 | 14,336→8192 | 2048→2048 | 512→256 | 0→0 | 73,944 |
| long_plain | 5→2 | 18,368→9096 | 18,320→9096 | 9192→9096 | 9000→9000 | 8→4 | 0→0 | 54,805 |
| long_styled | 9→2 | 18,266→8996 | 18,120→8996 | 9092→8996 | 8900→8900 | 8→4 | 0→0 | 78,214 |

After-drop extra is 0→0 in all scenarios and all four pairs, with no measured persistent difference. Capacities do not rise: strings equal or lower, row Vec slots halve, outer slots unchanged when retained. The dense case of 7,169 raw bytes and one visible byte retains an eight-byte String capacity, not the full raw markup length. Cumulative request savings (e.g. 345,088 bytes in styled256 retained) are not peak savings; actual held difference for that same case is 24,576 requested bytes (24 KiB), peak difference 25,302 bytes. No RSS/PSS, allocator fragmentation or whole application memory measurement.

## Remaining native gate and test recipe

Full development/native graph remains unavailable in the phase environment: unchanged lock Mermaid → plugin-abi → serde1.0.229 → serde_derive1.0.229 → syn3.0.9 (exact archive previously absent); native development also requires opencode-ui, opentui0.9.15/opentui-sys0.9.15 and pinned tree-sitter-hcl Git fad991865fee927dd1de5e172fb3f08ac674d914 plus other grammars. No substitution or pin changes.

For an already provisioned clean checkout:

1. Confirm baseline SHA and original target blob. Apply standalone candidate alone or the count-first cumulative delta after exact prior count patch. Confirm no other source changes.
2. From packages/cli-rs with existing pinned dependency graph, `CARGO_BUILD_JOBS=1 cargo test --locked --offline -p opencode-mermaid --lib` and `CARGO_BUILD_JOBS=1 cargo test --locked --offline -p opencode-mermaid --test all`. Include new plain projection parity/capacity test, existing styled parse test, limits, native markdown and oracle modules. Do not modify pins to obtain a pass.
3. Compare exact before/after diagram rows, width/height, colors and style/attribute spans across flowchart/state/timeline labels, ordinary, Unicode, malformed/nested emphasis, empty/adjacent BR, dense markup and partial streaming/width changes. Existing oracle compares actual rows and merged colored/attribute run output; native markdown fixture has a known baseline 348 differences from TypeScript, so independently require candidate equal to baseline rather than misreport all TS parity. Existing lifecycle tests and resize behavior unchanged.
4. For realistic larger native graph, profile actual projection contribution and complete renderer CPU/wall before making any global efficiency claim. Do not extrapolate isolated 31–53% reductions to TUI/full app or double-count the separate five count-only uses.

No product-native run or publication occurred while preparing these artifacts. Native gate remains HOLD; this is a ready source candidate and measured isolated result, not an accepted numbered DOT patch.
