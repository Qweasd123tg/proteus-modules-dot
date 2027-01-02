# Skip offscreen selection registration only for finite disjoint rectangles (V1.1)

SOURCE GO / native performance and acceptance HOLD. Proteus-harness/Proteus-android base 5abc0eed3b85dd504965d51273768bc313cac695, Root, gpui-lab, gpui-lab/src, gpui-lab/src/ui, gpui-lab/src/ui/transcript AGENTS.md at exact SHA explicitly NOT_FOUND; recursive live tree f74c16f2562a40a4c4c2911b19403494801c11d2 contains none.. {"gpui-lab/src/ui/transcript.rs":{"before":[107752,"ddddca5e357a445c33e1c5b9da32e7e37f410dd330dcecf80fb87e86d49d455b","2e25a6c0c06f0b050bd5feb41c51d4f73b2423df"],"after":[110755,"f27f827c0a437717c7403cddf21a6c75a525e47c57dc8b45656c71581fe8e243","4d1bfa14edd1befbe45fca98961a0c3843a923e2"]},"gpui-lab/src/ui/transcript/rich.rs":{"before":[14561,"80f2f2a65cb0bf00ab31d8d46d046edc331ce83fb92a2fa6ed2e3ba50c2a1625","1feb31103111032dd1875b65e1f3ecf994f2b2e8"],"after":[14675,"936ca71dffd5cdeded8d58ecc9b787964601e9f7546d9e2a6c759a5c43799877","a877b6360e8da2584473fe656f58c4fe5b2c8c45"]}}. Patch5252B SHA 7a70964b5252cdd1c29f0879af6348ed69a92e1735169a0c8a7bcd77c351ceea, blob abd27c179a26455c0d09e85decd1931ec17c9912, four exact forward/reverse hunks. V1 permanently rejected; do not apply it.

## Pinned source proof
{
  "package": "gpui-lab Cargo.toml pins gpui-pre =0.3.12. Cargo.lock gpui-pre 0.3.12 checksum 29db89613527079737f53752eab27fb65c9a7dd94979256c65a0e590c9fd34d8. Exact crate metadata https://docs.rs/crate/gpui-pre/0.3.12 identifies zed@d2a4fb6, resolved full commit d2a4fb6ded7c470be25d1541281da3882495b65b.",
  "exact_docs": "https://docs.rs/gpui-pre/0.3.12/src/gpui/window.rs.html — actual pinned package lines 5704–5717 registration, 6213–6247 dispatch, 4296–4336 replay and paint indices. These match source in the identified upstream snapshot. Package archive not downloaded, native gate must verify registry hash.",
  "snapshot_sources": {
    "geometry.rs": [
      122228,
      "965ae8f6c1d4bd2e7dcb43e253a99dd4363252b1ef6dc19c3031ea50c5192408",
      "234299825c92fd53e05d284559d166cce0d33dac"
    ],
    "window.rs": [
      416237,
      "9f4891f1e9c323d8d14a0624ce86c436cb9e623a52e8300a9b67ec0119f4aaa5",
      "4e2e1a798c4218acaed7871959d0f56f79b4880d"
    ],
    "canvas.rs": [
      2752,
      "3e09646e725d31c10a88be290c146d6a6e829e0be173e6bc82c138461668e646",
      "d57d2f604166626137403b746656f433a77579f2"
    ],
    "style.rs": [
      54139,
      "27753a378e4b3a30f535f796a592d1f2191c0f77580c99436ed1bfcd7b6a8da9",
      "323c79e004fef41ffce959ac67eee2600ab50d39"
    ],
    "div.rs": [
      230871,
      "73b930227fe8f3c1fb703c2e7529d16a3f372cf52ec2afe95397ed0ff63f65d7",
      "9b34aa23469eacd5c95b89655e50ca5332f7538c"
    ],
    "element.rs": [
      36300,
      "08aabac49d0b6224d1a4a289f9c6e38bda9b89ef4fca80c6f10936da604a7a61",
      "8f980bd53a99d0c2c8137d31c89c9cdb5a6c3e3e"
    ],
    "list.rs": [
      146493,
      "1c72571e6d3005db711eb9af99b352f5e594930deb4262568cb9745a1cfe52d0",
      "4268774881f6162776142941788dbd4e935934fa"
    ]
  },
  "snapshot_url": "https://github.com/zed-industries/zed/tree/d2a4fb6ded7c470be25d1541281da3882495b65b/crates/gpui/src (canvas/div/list under elements/)",
  "local_compat": "gpui-lab/compat.py blob9daedaae996f28ba96fbc1100c7385ab5e8c370b actual source transforms gpui-pre 0.3.12: touch_feedback only adds pending/release paint refresh and press claimed refresh; pressed_paint only modifies style for active touch; window_layout_engine adds fade handling and text primitives; list anchored_list changes scroll event handling and which outer items are in layout; no modifications to on_mouse_event push, dispatch_mouse_event iteration, replay index lengths, geometry, Canvas paint, child iteration or content mask implementation. style.rs transform modifies grid template, not style.paint. Source patch touches none of these dependencies/pins."
}
- Original long-row architectural finding: a local accepted projection of 1,000 plain paragraphs (23,998 ASCII bytes) produces one parent message row with 1,000 block Div/StyledText children and potentially 1,000 selection canvases (panel none). Source actual producer transcript.rs:1122–1131 list,1226 render_row,1915–1984 answer/rich_answer,2087–2143 selectable; rich.rs:169–249 paragraph/rich_selection. Source domain fixture only, actual device fragmentation not verified.
- Actual pinned Window on_mouse_event registration does only paint-phase assertion + push Some(boxed typed event callback) into next_frame.mouse_listeners; typed wrapper only invokes on matching event type. Dispatch computes hit test independent of that vector, traverses listeners capture forward and then bubble reverse, checks propagation after callbacks; omitted no-op callback cannot change relative order or propagation of remaining callbacks or pointer capture/cleanup. No hitbox, focus, cursor, observer or other registration side effect proved in source. PaintIndex samples actual vector lengths, reuse_paint transfers the stored range; old callback values are captured, not recomputed. Skipping permanently rejecting callbacks preserves behavior even if retained paint is replayed. New paint recalculates exact bounds/clip. Listener capture destruction is earlier, intended; old closure has no cleanup actions on End/Cancelled (only Started/Moved branch can act).
- Both original paint callbacks capture immutable same local bounds (Canvas argument) and clip=window.content_mask().bounds; event callback rejects unless the start_position is in BOTH, after checking bubble and Started/Moved. V1.1 uses the exact same captured pair before registering. Snapshot geometry.rs 1296–1325 computes left/top as origins and right/bottom as origin + size; contains at1468–1474 compares those exact endpoints half-open. Crucial pinned detail: Pixels PartialOrd at2944–2953 delegates total_cmp and therefore is NOT raw f32 partial ordering. Public From<Pixels> for f32 at2974–2985 returns the stored f32 exactly (inner field private). V1.1 computes all eight exact endpoints once via existing accessors, converts to raw f32, and returns false (registers original listener) if ANY endpoint is not finite, even if another axis is strictly separated; includes both NaN signs, infinities and finite origin+size overflow. Only then uses strict raw <. For finite floats raw strict ordering implies total_cmp strict ordering; signed zeros equal in raw comparisons so no false separation at touching +0/-0. Thus a skipped region has proven common-point impossibility under original actual contains. Old event predicates remain exactly unchanged for every retained listener. No geometry approximation, transform, pointer move or rounding. New paint recalculates exact captured pair; reused old captures are unchanged.
- Why actual stock callback stage is large: snapshot List::paint at1609–1650 sets viewport ContentMask and paints each item in prepaint.layout.item_layouts. For a single painted message row, Div::paint 2109–2140 paints every child (unless Display::None), Interactivity::paint 2561–2670 skips Visibility::Hidden only then uses style and intersected mask for children; Canvas::paint 74–88 calls callback with bounds through Style::paint at688–752 (continuation unconditional). Drawable::paint 519–545 directly forwards to element. Window::with_content_mask 4412 intersects then invokes callback even for empty clip, content_mask 4560 clones current mask or viewport. No per-child offscreen cull in these exact upstream paths. Local compat review as above. Thus offscreen child canvases in a freshly painted long visible Row will attempt registration even when strictly outside viewport. Native counter required to determine real D and any replay/culling differences.
- Patch adds a common pure geometric helper, early return in selectable and rich_selection before registration. Leaves canvas/layout/StyledText, rich table selection hits/flat, copy, link listener behavior, accessibility, all text shape and visual rendering unchanged. Distinct from previous covered-table selection HOLD, which changed build-stage table hit/flat ownership for covered panels; here table/paragraph build is untouched and no listener is removed if its captured selection area can intersect the clip.
Independent V1 peer found actual Pixels total_cmp ordering breaks V1 NaN test and conservative signed-zero assumption. V1.1 remedies by obtaining all eight exact computed endpoints once, using public raw f32 conversion, retaining all nonfinite endpoint cases and only using strict raw finite <. Independent exact V1.1 peer verified all four hunks, patch and source identities, guard and pinned Pixels proof/tests: SOURCE GO, native/performance HOLD. V1 evidence preserved separately and permanently HOLD.

## Source potential and cost
P attempted selection canvas paint callbacks, D strict finite disjoint; P→P-D actual listener registrations, includes one closure Box and listener slot per omitted callback. No elimination of canvas construction, no measured memory or frame claim. Example P1000/D980: 980 boxes omitted (source arithmetic). Vec capacity may remain from prior frames. Ordinary visible row adds 8 computed endpoint finiteness checks and up to 4 strict comparisons; native controls essential. All nonfinite or computed-overflow cases retain original listener, even other axis separated, signed-zero/touching retain conservatively. No public API or user permission changes.

## Test plan
- V1.1 source test covers all four finite strict axes against actual Bounds::contains, touching, partial overlap, inside, zero size, signed-zero touching both operand directions, both NaN signs and +/-Inf at each axis/size in either operand with other axis deliberately separated, overflow from finite origin+size in either dimension/operand. Native-target source test only, not run. Full device event parity includes capture/bubble, Started/Moved/Ended/Cancelled, scroll after original start moves outside clip, reappearance, exact edges, unusual geometry, overlay/popups, link/code/table/quote horizontal clipping, competing hit regions, retained/replayed frames, pointer capture and ordinary touch.
- Mandatory production-path instrumentation in an independent native debug/counter build, not this patch: count actual selectable and rich_selection canvas paint callback attempts P, strict disjoint D, emitted mouse listener registrations, actual next/rendered-frame listener len/live box count and replayed ranges, per-event callback invocations/propagation outcome. Release disassembly/allocator verify fewer boxed callback allocations; capture requested peak, retained PssAnon and late drop across viewport/close. Scene pixels/layout and all action results exactly same, selected target/word UTF8 range and copied text parity. No claim on shaping/canvas prepaint; keep per-stage separate from whole app.
- Model-free local fixture using stock visual display and no tool calls: plain and formatted 1/10/100/1000 paragraph single visible Row, very long wrapped first/last paragraph, many short ordinary adjacent rows, clip above/below and horizontal scroll, with/without modal panel, zoom/density, IME resize, repeated redraw/scroll and select. Verify actual message not fragmented in fixture; if native route fragments, report and use local view fixture preserving real stock UI. Interleave independent same-binary A/A/B release runs and capture CPU/wall complete draw + actual gesture-frame p50/p95/p99; ordinary single visible text, panel, short table, unknown clipping and replay controls mandatory. If native P-D no material reduction, or ordinary stable regression, HOLD.
- Future true paragraph virtualization remains separate: must model per-block measured heights and scroll anchor exactness, preserve rich spacing/quote/code/link/selection, accessibility and copy block keys, then compare full viewport pixels and offscreen layout, page/width/scale/IME change, repeated scrolling and old anchors. Do not conflate this narrower callback removal with nested virtualization or global CPU/RAM improvement.
No native execution/build, no pins/app main, draft only.