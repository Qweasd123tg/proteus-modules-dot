# Android GPUI Taffy: one cache entry for snapped bounds and raw origin

SOURCE GO / actual archive and native/perf HOLD. Current Android base 008009b3421ad97c3cc7ef32abc73ed473fb65c7; Current Android main 008009b3421ad97c3cc7ef32abc73ed473fb65c7 recursive tree a1a95851f5b0519de011c27d6b235829bccc62c7 no AGENTS.md, prior explicit directories NOT_FOUND. Current compat.py blob71f291d8 and Cargo.lock6894835b, gpui-pre0.3.12 checksum29db89613527079737f53752eab27fb65c9a7dd94979256c65a0e590c9fd34d8. No pin/Forge/main changes. Existing `text_layout_engine` transform composes paired_layout_bounds(flexible_rows(text)) before original remeasure_text insertion; same patched path list and existing replace_once exact preimages. `patch` evaluates all transforms before refresh_source; on mismatch aborts before replacing old overlay. Even no new path, refresh_source compares edited code before reusing identity.; gpui-lab/compat.py; {"bytes":30114,"sha256":"8736492f70d7753af22d98f3f6c23a6b4eddddd4b3e57cee594bf850fc3ed669","blob":"71f291d8b2c884976dde79d059229bc9c3ecd619"}→{"bytes":32833,"sha256":"dae2c2b8fbb66cd1024386c9c734aeb5b9c5d3457c295cbe61c9efa327e2c9fd","blob":"22204ecbd8b79147be182e945114aea8d83063f1"}; patch 3383B SHA 9e6a84790de226e04a47bebbac80c98000db8d0983bf3819a1e0defb0e0ee133. One strict compatibility hunk and eight exact underlying replacements independently verified.

One exact compatibility hunk forward/reverse. All eight upstream source replacements unique, reversed at recorded exact offsets including deletions, restored byte-identical upstream. Existing flexible_rows and remeasure transform remain in same sequence; exact package source text verified. No archive download.
{"old":{"bytes":28698,"sha256":"48a3e432b8a28aaacca2ade807e3f69a80dec8eed9bc1e0e36be04edcfeb4f24","blob":"7c12b5cb8c1dc06e38d03ccc367a67c64bb6bd0d"},"new":{"bytes":28605,"sha256":"698ddb9bf016887159e005c9bc6e57cf0314d630c164e018bd046433d382a8f9","blob":"c44ed9394ed545251e953ad0d5eb026991830473"}}
- Exact registry source verified via docs.rs crate Source→src→taffy.rs https://docs.rs/crate/gpui-pre/0.3.12/source/src/taffy.rs. Actual field, init, clear, invalidation, recursive layout function lines1205–1239 match upstream d2a4fb6ded7c470be25d1541281da3882495b65b blob7c12b5cb8c1dc06e38d03ccc367a67c64bb6bd0d. No archive download or checksum rehash. Replacement needles scoped to exact field/method fragments, no trailing blank dependence.
- Pinned upstream geometry.rs actual Bounds and Point derive Copy and Clone; Pixels is Copy f32. Window::compute_layout takes layout_engine out of Window then calls compute_layout and restores; Window::layout_bounds obtains scale and calls public layout_bounds, adds snapped element offset afterward (window.rs5508–5536). Same API and offset arithmetic. Existing Android `remeasure_text` callback only reads original Taffy node context and invokes measure, no access to these maps: current compat lines254–274. No external references to private fields; exact occurrence roster 33,35,48,49,57,58,209,210,357,371,378,388.
- Both maps in stock share key set/lifetime: initialized empty; layout_bounds cache hit returns snapped box only; miss recursively ensures parent's bounds and raw origin cached, inserts raw origin then computes snapped bounds then inserts bounds. No callback/observable field access between two inserts, arithmetic pure. If child computes first, recursion fills ancestor cache; raw origin remains unrounded device pixels and is parent raw origin + local location in exact same order. Combined Copy struct stores unchanged snapped bounds+raw origin, private recursive helper returns both, public layout_bounds unchanged. Parent lookup gets raw origin directly from same cached result, never derives raw origin from snapped coordinates. No scale policy change (including preexisting cache behavior for scale change), no change in snapping operations or input/layout size.
- compute_layout if computed root previously visited uses same subtree stack traversal and removes both old maps; now removes the paired entry once, same exact subtree and computed_layouts tracking. clear removes paired map once and same Taffy+computed_layouts; scratch Vec unchanged. Existing `remeasure_text` transform untouched, no callback change or new layout cache semantics. Raw origin insertion now occurs atomically with snapped bounds, eliminating possible only-intermediate map state not externally visible. Parent recursion depth unchanged, public wrapper extra call possible; ordinary/native gate.
Independent peer verified published gpui-pre0.3.12 source, unique transform/reverse, existing flexible_rows/remeasure preimages and mismatch guard before overlay retirement, same paired key lifecycle and no callback between paired old insertions. Raw device-pixel origin never derived from snapped bounds, public API/element offset unchanged. Archive checksum gate remains.

For N cached layout nodes, old 2N keyed entries across two FxHashMaps vs new N paired entries; duplicate key/table metadata eliminated, value fields unchanged. Cold fill 2N insertions→N, each nonroot miss old recursive cache lookup + origin map get vs same recursion returning raw origin directly (one fewer hash lookup), recompute invalidation two removals per node→one, clear two tables→one. Constructed 10k element-node layout gives 10k fewer entries, 10k fewer inserts, up to 9,999 parent lookups avoided; not actual stock tested node count, bytes, PSS, FPS or speed. Combined value size may alter bucket alignment and add copy/ABI return overhead, only native measured. Typical ordinary one/short nested node and cache hit controls required; actual hash capacity/size unknown.

## Uncompiled native fixture
Uncompiled source-only helper for actual pinned crate native Window/App context; direct Taffy fixed fractional sizes and margins, child/parent cache order and recompute invalidate. Baseline snapshot should compare old raw origin map; candidate private paired helper used for explicit check. No actual tests run.
```rust
// Test-only helper in pinned GPUI taffy.rs module. Run inside a real
// synthetic Window/App test harness at 1.0, 1.25, 1.5, 2.0 scales.
// It is not a standalone test; no fixture was compiled.
fn paired_bounds_layout_fixture(window: &mut Window, cx: &mut App) {
    use taffy::style_helpers::length;
    fn leaf_style(width: f32, height: f32) -> taffy::style::Style {
        let mut style = taffy::style::Style::default();
        style.size = TaffySize { width: length(width), height: length(height) };
        style.margin.left = length(0.5_f32);
        style.margin.top = length(-0.75_f32);
        style
    }
    fn expected(
        engine: &TaffyLayoutEngine,
        id: LayoutId,
        scale: f32,
    ) -> AbsoluteLayoutBounds {
        let node = engine.taffy.layout(id.into()).unwrap();
        let raw = match engine.taffy.parent(id.0) {
            Some(parent) => expected(engine, parent.into(), scale).outer_origin
                + Point::from(node.location),
            None => Point::from(node.location),
        };
        let far = raw + Point::from(Size::from(node.size));
        let bounds = (Bounds::from_corners(
            raw.map(round_half_toward_zero),
            far.map(round_half_toward_zero),
        ) / scale).map(Pixels);
        AbsoluteLayoutBounds { bounds, outer_origin: raw }
    }

    let mut engine = TaffyLayoutEngine::new();
    let leaf = engine.taffy.new_leaf(leaf_style(7.25, 5.75)).unwrap();
    let sibling = engine.taffy.new_leaf(leaf_style(9.5, 3.5)).unwrap();
    let parent = engine.taffy.new_with_children(
        leaf_style(50.75, 20.25), &[leaf, sibling],
    ).unwrap();
    let root = engine.taffy.new_with_children(
        leaf_style(90.5, 70.5), &[parent],
    ).unwrap();
    let scale = window.scale_factor();
    let available = Size {
        width: AvailableSpace::Definite(Pixels(100.)),
        height: AvailableSpace::Definite(Pixels(80.)),
    };
    let root_id: LayoutId = root.into();
    let leaf_id: LayoutId = leaf.into();
    let sibling_id: LayoutId = sibling.into();
    let parent_id: LayoutId = parent.into();
    engine.compute_layout(root_id, available, window, cx);

    // Child first recursively creates parent entries; later parent/sibling
    // queries are hits. Check unsnapped origin separately from snapped box.
    for id in [leaf_id, parent_id, sibling_id, root_id, leaf_id] {
        let reference = expected(&engine, id, scale);
        let actual = engine.absolute_layout(id, scale);
        assert_eq!(actual.outer_origin, reference.outer_origin);
        assert_eq!(actual.bounds, reference.bounds);
        assert_eq!(engine.layout_bounds(id, scale), reference.bounds);
    }
    assert_eq!(engine.absolute_layout_bounds.len(), 4);

    // Recomputing the same root must invalidate its cached descendants.
    engine.taffy.set_style(leaf, leaf_style(12.25, 9.75)).unwrap();
    engine.compute_layout(root_id, available, window, cx);
    assert!(engine.absolute_layout_bounds.is_empty());
    for id in [root_id, parent_id, leaf_id, sibling_id] {
        let reference = expected(&engine, id, scale);
        assert_eq!(engine.layout_bounds(id, scale), reference.bounds);
        assert_eq!(
            engine.absolute_layout_bounds.get(&id).unwrap().outer_origin,
            reference.outer_origin,
        );
    }
    engine.clear();
    assert!(engine.absolute_layout_bounds.is_empty());
}
```
- Test actual pinned Android compatibility overlay baseline/candidate in real model-free native UI, ordinary leaf and nested flex/grid, fractional scale 1.25/1.5/2, negative/top margins, absolute layout/scroll offsets, cache hit child-first vs parent-first, root and subtree re-compute after width/style changes, text remeasure callback prepaint with old runs, frame clear/reuse. Exact raw origin, snapped boxes, pixel/HitBox/accessibility parity, same Taffy measure callback calls; no changed coordinate rules. Separate headless fixture only source test and real actual device checks acceptance.
- Measure actual map entries/capacity/allocated bytes, requested/peak/steady memory, hash operations, ordinary warm hit CPU, deep/nested large visible transcript/sidebar layout real fixture counts and whole frame only on GPU. Large synthetic 10k nodes isolated, native actual visible N recorded rather than assume. If ordinary recursive Copy/ABI cost or cache hit regressions offset map saving, HOLD. No measured whole-app claim.
No native build/run/archive/pin or app main changes. Draft only.