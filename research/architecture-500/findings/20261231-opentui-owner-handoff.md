# OpenTUI owner handoff: incremental Markdown list reconciliation and no-hook leaf transport

**Source-only, no candidate or acceptance number.** Do not change the Proteus platform's dependency pin, native API, generated types, app branches or registry checkout. This is an independently actionable handoff to the OpenTUI owner. Actual native list shape and operation counters remain **unverified**; numeric work model is conditional, not measured application speed, CPU, bytes or PSS.

## Baseline / provenance

Proteus TUI base `ce0fb189766649bf7780018b6e11c98e517b1fb9`, cumulative through #1406. Existing [published TUI diagnostic](../profiles/tui-native-diagnostic-20261231/REPORT.md): `stream` 22,507 events, 51,593.603 ms normal CPU, 137,300 UI-thread allocations and 118,244,434 B cumulative Rust allocation traffic. Fresh native headless unoptimized test artifact SHA256 `77051005f61ae3054f33e537b7dd15984f62d1d56ffbdcb244196e34d2b49f36`; separate N256 site log SHA `d6c1498af4c9ba23801f07089f9a0d23c79e7d0e7babced3c3515a5c8de7a7ba`. Approximate frequency 54.8% associated with feed_prefixed, including write_prose14.6%, update_list11.0%, EncodedSpans10.5%, read_leaf6.9%. These are sampled allocation-frequency percentages, not time, bytes or exhaustively attributed profiles. `store_stream` different harness/thread; do not subtract CPU.

Pinned `opentui = =0.9.15`, `static`, `tokio`, `tree-sitter` in `packages/cli-rs/Cargo.toml:43`, `opentui-sys=0.9.15`. Registry `.cargo_vcs_info.json` owner `anomalyco/opentui` commit `fcafd6fbdfe864d3b414becef2da134a6e8c8c97`, subdir `packages/rust/crates/opentui`. Exact registry package `opentui-0.9.15`. The pinned host `opentui.h`/`libopentui.a` and actual build target archive `opentui-sys/b13fd2550ff61e73/out/libopentui.a` identical SHA `42c189b0bacbea01dd87645702670d40ea3e8612069f6c149efdfde00278ec2a`. There is **only a static archive and fixed test executables**, no shared OpenTUI library and no existing generic arbitrary-input CLI exposing private Markdown block state/list visits. Do not inject into a running process or attempt to load a PIE executable; actual counter requires owner test compile. No compiler or executable launched for this audit.

Source SHA256:
- `src/widget/markdown.rs`: `9357a382a2cf18c8c15551fa19d1a6032478735092a90ebe8f9000e57b0b8170`
- `src/native/markdown.rs`: `00c380320e00d7c520b12be4227124f51f5d1f6bd72a186ecc81f6f2997a4fd2`
- `src/style.rs`: `158545fc723d1ec01f6affab3df0d6fd440a28622584945905b0f0735f473c73`
- `src/widget/text.rs`: `ed67579fcdc64418b557e4bd18bdd159fd7cb9efb8cf2fad69b8b7ffcee79934`
- `opentui.h`: `f520b98b75c71bf4307d485c48d44aaf399240e039950c0b98be8830a8466581`

## 1. Strong owner-side architectural cut: list-level structural deltas

### Producer and source model

TUI `tests/all/perf.rs:32-36,94-117,1100-1109,1130-1188`: initial step and text-start (2 events), exactly 20,000 text deltas to one ordinal, batches20 with adjacent payload merge, applied and waited for sync, final text-ended carrying authoritative text. Every 10 deltas one 64-byte pattern:
```
The parser now handles **nested** groups and `escapes`.

- item
```
Next similarly unindented prose is a lazy continuation of the previous list item's paragraph under CommonMark. The expected parse is initial top-level paragraph, then one loose unordered list with 2000 direct items each containing one prose leaf; final `done streaming` lazy continuation. Native actual block shape not established. At each text batch boundary `TextPart::show` (TUI `messages/assistant.rs:114-148`) trims whole source; `find_view.rs:1068-1083` certifies prefix via `with_markdown`, append only the delta or set fallback. First text batch includes18 deltas, then 20 each, final one 2+text-end. If one growing list and one list refresh per batch, 1000 batches with item counts 1,3,...,1999 plus final 2000 => **1,002,000 item visits**. Raw text 128,014 B incl `done streaming` (no trailing LF at end), cumulative previous displayed-prefix lengths64,054,000 B. Stream end later, on completed message after tools; another finish/refresh is possible and not included. Extra synchronization/viewport refreshes possible, not measured. Actual `frame()` conditional, not frame count assertion.

Why work grows: OpenTUI `widget/markdown.rs:837-865,868-926` applies changed blocks incrementally; `after_change:940-970` calls `Refresh::parent_changed:1527-1536` even for a text-only changed paragraph under an item. `Refresh::lists` BTreeSet throws away structural reason. `finish_refresh:972-979` invokes `update_list:1287-1358` once per tracked list: scan to subtree end; allocate `Vec<&Shown>` of all direct items, scan subtree again; determine tightness using BLANK_AFTER or children/gap; set list gap; determine ordered width from count; format marker and compare every item's label; set body.gap for every item. Cached labels avoid many native marker writes, not traversal. For the expected shape, 1,002,000 item visits and approx 4,008,000 descendant inspections across the first two full passes, and at least 8,016,000 B cumulative reference slots (8 B each, fresh per update; actual capacity growth/realloc and extra passes/calls not counted). Unknown exact native layout/cache/no-op behavior; this is source-level conditional workload. Necessary output work in the simple fixture: 2000 unique new markers, plus bounded prior item's structural changes and one first loose-gap transition; old finalized items unchanged, unordered marker width constant. Aim near O(new/affected items), not O(all retained items) per append. Number of item touches after exact delta proof likely low thousands, not necessarily only 2000. Existing text parsing, markdown leaf rendering and native layout remain separate costs.

### Design / exact producer invariant

Owner files `packages/rust/crates/opentui/src/widget/markdown.rs` `Refresh`, `update`, `after_change`, `update_list`, `Shown/Rendered::Item`, `Removed`, `rebuild_subtree`; no public API or native ABI change required for first list change. Carry per-list structural event plan through `Refresh` instead of only set of IDs: new/removed direct item, direct item flags (task/check/blank), list ordered/start/OPEN/TIGHT, changed parent/kind, same-item adjacent direct child source-gap boundary (only where # newline criterion can change), list topology. Maintain authoritative per-list direct item order/indices/count and cached rendered marker width/gap, with incremental change certification. For trailing append with unchanged retained prefix, new item(s) add marker/spacing only; update affected previous/current item if direct flag/source-gap changes. Ordinary text-only descendant writes and deferred link resolution that change *only leaf output* do not alter list geometry. An open list's existing known loose witness with unchanged BLANK_AFTER or unchanged adjacent-child gap can skip rescanning because existence remains true; do not assume a loose flag is permanently monotone when replacing/finishing/reparsing. Closing uses engine TIGHT exactly; fallback all on changed gap or digit width, new ordered start/style marker, task markers/theme/conceal/hook option rebuild, structural suffix removal/reuse or any uncertified event/parent change. Fallback uses existing full update_list and reestablishes cache; no semantics inference from source prefix length alone. For ordinary small lists avoid extra complexity and memory if not worth it; outline path keyed by exact structural events, not arbitrary thresholds without evidence.

Proof must include old/new **block identity and actual painted screen+style, scroll geometry, selection copying and click targets** at each frame; keep hook and code renderers and read_changes ordering. Strict A/B includes unordered/ordered width 9→10 and99→100, non-1 starts, toggling task/check, tight/loose/open/closed, sibling blank lines, same-item 2 blocks and gaps, nested quote/list levels, partial line changing kind, setext heading, table, reference defs changing committed leaf output, suffix removal/reuse/set/reopen/finish, theme/markers/conceal/hyperlinks, /find hook and previous target frame. Need exact no regression small changing lists, no task markers lost, no old label/cache stale.

### Minimal owner test-only instrumentation/command sketch (not implemented)

In isolated owner checkout at exact commit, inside `src/widget/markdown.rs` tests (private access, same existing TestApp): add `#[cfg(test)]` thread-local Cell counters for `update_list` entry, end-range predicate inspections, direct item collection inspections, `items` loop touches, actual label writes, actual body.gap calls, new/old marker ID changes. In `Markdown::apply` optionally collect change/removed count, actual `block.parent`/kind/flags under existing `blocks` borrow after each feed. Do not instrument release benchmarks; compare counters only in separate diagnostic builds.

Fixture mirror, safe Rust sketch (not a patch; add inside test module):
```
let h = TestApp::new(120, 40); // then separate with_hyperlinks control
let doc = Markdown::new(h.app()).streaming(true);
h.root().add(&doc);
let words = ["The ", "parser ", "now ", "handles ", "**nested** ",
             "groups ", "and ", "`escapes`", ".\n\n", "- item\n"];
let mut raw = String::new();
let feed = |doc: &Markdown, raw: &str| {
    let trimmed = raw.trim();
    match doc.with_markdown(|shown| trimmed.starts_with(shown).then_some(shown.len())) {
        Some(n) if n == trimmed.len() => {},
        Some(n) if n != 0 => { doc.append(&trimmed[n..]); },
        _ => { doc.set_markdown(trimmed); }
    }
};
for i in 0..20_000 {
    raw.push_str(words[i % 10]);
    if (i + 3) % 20 == 0 {
        feed(&doc, &raw); // 18 first, then 20; collect private blocks/counters
        // verify exact current kind/index/parent and direct item counts,
        // compare old/new screen, scroll extent, target/selection in controls.
    }
}
raw.push_str("done streaming");
feed(&doc, &raw);
// Capture counters separate before finish; actual tool-only updates are no-change.
doc.streaming(false);
// Compare final state and capture separate finish delta.
```
Use private `MarkdownInner.blocks` to validate predicted single list and direct item counts versus actual native blocks, not source regex. Name test `stream_list_delta_projection`. From owner's crate `packages/rust/crates/opentui`: `cargo test --locked --offline --lib --features static,tokio,tree-sitter widget::markdown::tests::stream_list_delta_projection -- --exact --nocapture --test-threads=1`, one job, isolated pinned native archive already available. Separate optimized owner harness with System global allocator, no counters; A/A+B mixes, 1/2/4/20/100/2000 items, same total text varying batch cadence; count allocation builds separately. Only after native A/B and upstream approval remeasure Proteus integration on a supported dependency update, never silent pin change. Owner may run existing full Markdown widget tests as regression check and integration `perf::stream` plus representative OSC8-capable terminal after compatible release.

## 2. Separate owner-side no-hook leaf read/re-encode cut

Actual `perf::stream` uses `support::mount→TestApp::new` (`tests/all/support/mod.rs:415-417`, pinned `testing.rs:60-80`); no forced OSC8 (`TestApp::with_hyperlinks` separate). TUI default conceal rendered `messages/list.rs:70-75`, new TextPart uses `view_without_hook`, then installs hook only `may_hold_math` ($ or \\( marker with math renderer) or `ses_` (`assistant.rs:120-127`, `ui/src/markdown.rs:267-271`). Current fixture lacks all markers. Thus no-hook host writing legitimate in this synthetic terminal, while normal conceal+OSC8 uses native direct binding (not these same frequency shares). `host_writes:793-795` requires exact `OT_MD_CONCEAL|OT_MD_HYPERLINKS` ignoring math, no hook. Native pinned `opentui.h:1995-2002` explicitly same condition; simply flip the Rust guard or force synthetic hyperlinks in app would alter display/semantics. Terminal without hyperlink displays `label (url)`; source mode exposes markers. Styling and selection semantics cannot be discarded.

Path `write_prose:1074-1110`: `MarkdownDoc::read_leaf:169-215` first asks size, allocates bytes+chunks+span flags+urls, copies; read equality retains leaf; `leaf_spans:370-408` allocates InlineSpan vector, owned UTF8 per chunk, links, math when relevant; absent hook, map content Vec, hash; `Text::set_text:81-99` hashes again, `Content::from<Vec<Span>>` passes owned spans, `Node::set_spans:333-339` re-encodes `EncodedSpans::new:533-552` into same shape bytes/chunks/urls before native set. At least current leaf bytes traversed/read and another owned copy into spans, hashed twice, rejoined/copied again, then native accepts; need one parser output projection and one native install in no-hook/no target identity case. Actual leaf read counts not measured, so no numeric savings claim. `Node::set_styled_raw:342-...` already exists; owner can internal safe `Text` identity projection API (keep hash/cached node/selection refresh and exact result handling, use existing raw setter), directly submit parser bytes/chunks/urls after validated exact normalized equivalence, reuse retained read buffers by swap/scratch. Require valid UTF8, exact chunk coverage/count, resolved color attrs canonicalization (`Color::from_raw` unknown-intent behavior), empty/zero spans/links, plain-content route, normalization/selection recompute, rejected call behavior, style/theme changes, target frame handoff and native bind reconnect; fallback to old decode/encode whenever not certified. Avoid raw C bypass from app. If caller truly has a hook, preserve inline transforms/math/session links and target ranges; a separate future owner option can expose existing native hook filter (`opentui.h:1890-1903`, HOOKED flag1955), Rust `MarkdownOptions` only flags/style, no filter exposed. Filter substrings must certify semantic equivalence on parsed inline content not naive raw marker check; /find, arbitrary hook, no-conceal and no-OSC8 all retain exact fallback. This is not a fix for this headless no-hook trigger itself; list delta remains primary regardless terminal.

Public TUI `Markdown::append`/`set_markdown` internally invoke private `apply/update_list/write_prose`; no current public dirty-suffix list update, per-block selection of native projections or filtered hook API. Splitting document by apparent list/blank markers breaks lazy continuation, lists, reference definitions, links, custom block and click/selection semantics. `committed_block_count` documents late link-definition changes to committed blocks and this fixture's entire open list is not a committed prefix. Skipping intermediate frames changes observable streaming. Thus no sound in-zone call workaround identified; retain handoff as independent owner architectural improvement. No product source/pins/branches changed; no benchmark, no acceptance count.
