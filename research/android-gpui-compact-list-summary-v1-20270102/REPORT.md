# Android GPUI compact list summary measurement predicate

SOURCE GO / actual package archive/native performance HOLD. Proteus-harness/Proteus-android base 008009b3421ad97c3cc7ef32abc73ed473fb65c7; Recursive tree verified current and non-truncated, no AGENTS.md; earlier applicable paths were NOT_FOUND.; gpui-lab/compat.py; old 71f291d8b2c884976dde79d059229bc9c3ecd619 30114B 8736492f70d7753af22d98f3f6c23a6b4eddddd4b3e57cee594bf850fc3ed669, new 9d4c88c74e47e494b20b7257fdea1e5d7f34376d 31275B 6aee6764d3f5c7b025be6a38c6a1e9e74c296729cb3eec20035836a1109fb793; patch 1601B SHA f0a45d9c993a582a464be2283684124c137a3dcc607790ac3ec6206f2b324bba. Exact one strict compatibility hunk and five underlying substitutions fwd/reverse independently verified.

gpui-pre 0.3.12 SHA256 29db89613527079737f53752eab27fb65c9a7dd94979256c65a0e590c9fd34d8; gpui-pre-sum-tree 0.3.12 SHA256 6085e61458366decd21491396b0b90b3adf928f2ec27e170c4d3c9fba455d536; current Cargo.lock blob 6894835bfd86b23cb0092d4c4cc9bbc8902e6d31. Both exact docs.rs package metadata identify Zed d2a4fb6ded7c470be25d1541281da3882495b65b. Package archive not downloaded/rehashed; existing pins unchanged.
- Actual app creates a ListState at ui/mod.rs:239, adds exactly one GPUI list item for each current transcript projection item at transcript.rs:1056–1077, then uses GPUI list() at 1126–1133 with width/visible constraints. This receipt does not claim 50,000 projected items are resident in actual stock workload; the synthetic real type fixture at 50,000 is an explicit conditional case.
- Exact pinned upstream list.rs blob 4268774881f6162776142941788dbd4e935934fa. Full source occurrence scan: rendered_count only field, the two constructors, and add_summary; unrendered_count same plus sole read at 1034 equal to zero. Exact package visible source extracted L4208–4216 (fields), L4936–4938 (only consumer), L5569–5614 (constructors and combination). Private ListItemSummary, private ListItem and StateInner. Existing ListState Debug prints only ListState; no consumer of Debug or PartialEq field representation found. Scroll Count and Height dimensions use count and height only, same order and arithmetic; focus filtering reads independent has_focus_handles; is_scrolled_to_end reads independent has_unknown_height.
- Unmeasured with no hint sets true and unknown true; with hint sets true and unknown false (including zero height). Measured sets false and unknown false. `with_measurement(...,false)` produces hinted unmeasured; `true` measured. `splice_focusable` creates no-hint unmeasured, `apply_uniform_item_height` creates hinted unmeasured, `remeasure_items_with_scroll_anchor` creates unmeasured retaining original size hint, width change resets to no hint. All constructors and updates still use the same ListItem variants; only their summaries change. Default is false, boolean OR is equivalent to sum of nonnegative count == 0 for any valid usize item cardinality, since unmeasured count <= total count. A corrupt/overflowing impossible tree cardinality cannot practically be allocated; no overflow behavior changes in valid states. The existing measure_all early exit uses Measure(bool), not count; completion remains !has_unmeasured. No coordinate, scroll anchor, focus, layout order, cache invalidation or measurement readiness changes.
- Exact gpui-pre-sum-tree package visible source Node L3171–3184 stores one summary and fixed-capacity array of item_summaries or child_summaries; TREE_BASE L1936–1939 is production 6, thus 12 slots plus node summary. Pinned upstream blob 352db3c65a3976e94ddbe6ba222c4d29d38202b0 has from_iter grouping 249–310. Source test fixture constructed packed tree of 50,000 items yields level counts [4167,348,29,3,1]=4548 nodes, 59095 initialized summaries (50,000 per item, 4547 per child, 4548 node aggregates), 59124 array-capacity-plus-own positions. On each initialized summary eliminate 2 usize fields/add 1 bool, 118190 usize instances removed and 59095 bool added in that constructed tree. Actual Node/ListItemSummary layout padding, Arc allocation, allocator size classes and measured bytes require native size and allocator profiling; no MiB prediction or application speed claim. On each combine replace two integer adds with one OR, no new allocations.
- Compat anchored_list existing transform invoked specifically on gpui-pre 0.3.12 src/elements/list.rs. Five new replace_once transformations match full exact upstream source once, reverse once; all package source needles visually exact, no reliance on blank lines. Existing anchored_list edits frame_step/list layout only; disjoint from new field/constructor/combine and measure_all completion predicates. Existing refresh source checks transformed file bytes before reuse. No version/pin/Forge edits, no archive acquisition. If actual source differs, replace_once fails before retiring prior overlay.
Independent peer verified all private occurrences, rendered_count unused, only unrendered_count==0 consumer; OR exact zero predicate including hinted size0, measured false/default false. Independent height/focus/count unchanged; private summary, SumTree compares items. Exact pinned source receipt from producer; actual archive checksum remains native gate. Packed 50k items, 4548 nodes,59095 initialized summary instances (59124 capacity slots incl node-owned summaries): 118190 usize field instances removed, 59095 bool added. Actual layout padding, alloc and CPU unknown, no measured bytes. Source count only.

## Native fixture source, uncompiled
```rust
// Native unit fixture (insert within pinned GPUI list.rs for both A and B only).
// For A use summary.unrendered_count != 0; for B use summary.has_unmeasured.
#[test]
fn compact_list_summary_parity_fixture() {
    fn assert_semantics(tree: &SumTree<ListItem>) {
        let summary = tree.summary();
        let expected_unmeasured = tree.iter().any(|item| matches!(item, ListItem::Unmeasured { .. }));
        let expected_unknown = tree.iter().any(|item| matches!(item, ListItem::Unmeasured { size_hint: None, .. }));
        assert_eq!(MEASUREMENT_PREDICATE, expected_unmeasured);
        assert_eq!(summary.has_unknown_height, expected_unknown);
        assert_eq!(summary.count, tree.iter().count());
        // This fixture uses integer px heights only. Preserve bit-for-bit
        // height/order separately with actual native fractional layout tests.
        assert_eq!(summary.height, tree.iter().fold(px(0.), |height, item| height + item.size_hint().map_or(px(0.), |size| size.height)));
    }
    for count in [0, 1, 11, 12, 13, 144, 145, 50_000] {
        let list = ListState::new(count, ListAlignment::Top, px(0.));
        assert_semantics(&list.0.borrow().items);
        list.apply_uniform_item_height(px(0.));
        assert_semantics(&list.0.borrow().items);
        list.apply_uniform_item_height(px(13.));
        assert_semantics(&list.0.borrow().items);
        let mut state = list.0.borrow_mut();
        state.items = SumTree::from_iter((0..count).map(|index| {
            let item = ListItem::Unmeasured { size_hint: None, focus_handle: None };
            match index % 3 {
                0 => item,
                1 => item.with_measurement(size(px(3.), px(17.)), false),
                _ => item.with_measurement(size(px(3.), px(19.)), true),
            }
        }), ());
        assert_semantics(&state.items);
        state.items = SumTree::from_iter(state.items.iter().map(|item| item.with_measurement(size(px(2.), px(11.)), true)), ());
        assert_semantics(&state.items);
        drop(state);
        list.remeasure();
        assert_semantics(&list.0.borrow().items);
        list.splice(0..count, 1);
        assert_semantics(&list.0.borrow().items);
        list.reset(0);
        assert_semantics(&list.0.borrow().items);
    }
    eprintln!("summary={} node={} treebase={}", std::mem::size_of::<ListItemSummary>(), std::mem::size_of::<sum_tree::Node<ListItem>>(), sum_tree::TREE_BASE);
}

```
This is a native test plan only, not executed or compiled; placeholder MEASUREMENT_PREDICATE must be replaced per A/B as shown. Before native acceptance compile actual patched GPUI with correct test support and run full existing List test roster including measure_all width change, provisional, remeasure, focusable splices, tail, drag, zero-height, horizontal padding, anchored backward fill. Add Android model-free long visible transcript actual scroll captures: 0/1/20/500/5000/50000 projected rows; ordinary short row, mixed hints, live streaming tail growth, width/theme/rotation/reflow, focusable list elsewhere, IME and anchored backward fill, row prepend/drop. Compare public logical offsets, bounds, visible indices, scrollbar ranges, focus/scroll interactions, and fractional pixels exactly; count actual render/measurement calls. Measure actual native type sizes, retained/requested allocator bytes/cold/warm PSS anon, CPU, phase/whole app, native device controls and late-drop; run repeated A/A+B. No native size assumption or performance acceptance.
Peer fixture caveat: uniform height zero then13 may preserve existing hints; use fresh list/reset before13 to exercise nonzero uniform concretely. No native build/run/archive fetch or product main/pins/Forge, draft only.