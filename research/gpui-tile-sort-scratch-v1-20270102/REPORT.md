# Release one-shot tile scene sorting scratch after finish

SOURCE GO / native, measurement, acceptance HOLD. Desktop base 413174aefabab1876ab9712aee37a784cf59a40e; AGENTS 2ba36ac814f65b3e47ccbbf346c3a64173addcc7.

## Exact identities
{
  "layersBase": {
    "bytes": 23868,
    "sha256": "20a5664a5832e7a8442863989bee269617b15c6c3df2017a722e2f1f61986c0e",
    "blob": "e82467241faee69750297a8453c231d0da6c9f6c"
  },
  "layersCandidate": {
    "bytes": 24138,
    "sha256": "7fe0f8a2cda7e7f6e34899ba5395fe4be708b5c32e820ffc599ecd8f64d37e0f",
    "blob": "f1770c6372ffa346cf3e9603ab7a874df063db99"
  },
  "sceneBase": {
    "bytes": 34965,
    "sha256": "71759e71ed7f7831da09c1ee19aa3eadbba7017433a91ab0295c8ba0d668352a",
    "blob": "4815bd27cc081e797c111f29230265da99237218"
  },
  "sceneCandidate": {
    "bytes": 38253,
    "sha256": "f4692544fbdea8e22a4a62aea3c9bbb8ef345c4afed05301c722c6b86033005f",
    "blob": "fbee830f0b1122f560319d71bb65ef39e00e6f0d"
  },
  "patch": {
    "bytes": 4370,
    "sha256": "0cf8b784db564512cb63750fb207ba512c59982d906330f663331c7219414312",
    "blob": "f641e369e1fd08109ed403d7b63eb37fe5a55df8"
  }
}
Two strict forward/reverse hunks independently matched.

## Proof
- LayerFrame::tile_scene in layers/scene.rs e8246724…111–135 always starts Scene::default, copies/translates only intersecting operations, finishes and returns. New single private field assignment scene.sort_scratch=Default::default() after complete finish. Public method/signature/return type unchanged, no new API/helper, same typed primitive data, paint_operations, primitive bounds/tree, layer frames, clip scopes, native views and animations; no cache or order changes. SortScratch only temporary 4 index vectors and 8 typed gather Vecs, fast/scene.rs4815bd27…20–41,44–56,276–280,348–385. On sorted input sprites still pack keys, unsorted gather retains typed capacity. All are scratch allocations, default empty, no output references into scratch. No rounded clip compilation change; only root scratch release, not recursively child scratch.
- Actual WGPU consumer fast/layers/raster.rs be3f8180…27–35 builds one fresh Scene per planned tile and collects all in Vec. fast/frame.rs c2f1fccf…300–327 plans each by shared references; upload uses primitive arrays 484–489 and path payload 238–239; globals use quads.len349; DrawGraph borrows typed scene data and batches, rounded clip groups use child layer scenes, record650–663 rasterizes; tile scenes never finish/re-sort/clear again before end of record_with. Tile cache begin_frame validates generations/textures, retains no CPU Scene; actual path has same number of scratch allocations per tile and deallocations (just earlier drops), no added allocation, sort or iteration. Connector audit 57 exact visual Rust files (WGPU subtree, gpui layers, layer tests, scene/rounded clip) found sole production tile_scene call raster.rs34 plus existing tests. No claim exhaustive outside scoped vendor; other hypothetical public caller can finish again, allocating fresh scratch, same output. Scene::finish only uses scratch for sorting, and Scene::batches uses typed arrays; no paint log loss. Existing scene clear/reset remains unchanged.
- Old gather clones Copy values into output and only owning types are PaintedPath Rc/Apple PaintSurface. For freshly built tile the old scratch values are duplicate owners of the same permutation of current typed data. Dropping duplicates early cannot invalidate any still-rendered primitive, which retains its own owner, and paint log remains unchanged. No main rendered Scene scratch release, no row/clip cache change, no hidden retry semantics. Public reuse can call finish again; buffer capacity no longer reused, functional output identical. Native tests remain required.

## Potential and risks
Requested retained backing capacity per prepared tile s_i = sum(Cap_i(T)*size_of(T)) over existing typed scratch plus 4 existing integer vectors (u32/u32/u64/u128). Old holds sum_i s_i across all planned tile Scenes through upload/draw; new releases each before collection. At building tile j it may still need current s_j, so no reduction claimed for peak inside that one tile. Conditional aggregate exact 10k Mono typed slots at 112B conventional estimate =1,120,000B plus index capacities (actual size_of and capacity required). Sorted tiles may retain only packed key scratch (8B per narrow key or wide16B, actual capacity unknown). Actual dirty tile histogram and unsorted counts not measured. No global RAM/PSS/FPS claim. No new semantics added to tile-scene public data. Non-additive with scene in-place permutation prototype and other GPU memory candidates.
Deallocation and Rc/CFRetained duplicate refcount drops move into tile-plan critical path instead of end of frame; number of source requests and frees same in real one-shot route, allocator timing/reuse/RSS and CPU may differ. Ordinary sorted/zero dirty and heavily dirty controls with A/A+B, actual requested peak/retained at each raster before next plan then uploads; real GPU pixel/FPS/p95, frame phase CPU required. Keep source-only HOLD if no material aggregate memory win or adverse ordinary CPU. No capability to verify Apple/WGPU native here.

## Native test gate
One actual native-type source test in fast/scene.rs: real LayerFrame with two grouped Mono glyphs same order and ascending/descending TileIds, both sorted output [1,2], original paint operation IDs retain authored order, all 12 scratch capacities zero, Scene description and len stable; finish again re-allocates key scratch and leaves same typed IDs/description/operation count; repeated layer.tile_scene produces same description. Layer primitives code 6400B blob source confirms group same order and authored sequence. Existing native layer/tile/pixel tests remain intact. Test not executed. Ordinary empty/one primitive, ordered/unordered Mono/Subpixel/Quad, normal dirty tile vs zero dirty, multiple tiles/negative/sliding, paths+rounded groups, actual pixel and batch parity, public re-finish, A/A+B matched release and GPU. Scope only root tile scratch; nested clip child allocations not claimed.
Independent peer verified exact WGPU consumer ownership, cache stores textures not Scene, and duplicate owner drops. Public re-finish remains functional but may allocate. No native execution, no application/main/pin change.