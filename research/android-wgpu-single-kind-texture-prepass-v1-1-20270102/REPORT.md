# Android WGPU: ordered texture preparation for zero/single sprite kind (V1.1)

SOURCE GO / exact archive and native/performance HOLD. Android base 008009b3421ad97c3cc7ef32abc73ed473fb65c7; Current HEAD 008009b3421ad97c3cc7ef32abc73ed473fb65c7 recursive tree a1a95851f5b0519de011c27d6b235829bccc62c7 no AGENTS.md; current manifest/compat re-read. Existing compatibility generation exact replace_once lines143–146; all transforms evaluated before refresh_source line137, sorted files in identity line136. New wgpu_renderer.rs registered in existing gpui-pre-wgpu map. Source mismatch aborts before wgpu overlay replacement. No pin, Cargo.lock, Forge, app main or other repo changes.. gpui-lab/compat.py old {"bytes":30114,"sha256":"8736492f70d7753af22d98f3f6c23a6b4eddddd4b3e57cee594bf850fc3ed669","blob":"71f291d8b2c884976dde79d059229bc9c3ecd619"}, new {"bytes":33547,"sha256":"be2635aa59bebda645a9577ff04448f70d810026aab30d7610911d55879313b3","blob":"081f3f4281e062b20582342a293b031aaeeb0807"}; patch 4629B SHA ef8cc2708cb319a29e5da2f431cd3c347345d206e67664eef30208a2ae81c458. Two strict forward/reverse hunks independently verified.

Only narrowed compatibility needle/replacement at closing brace (no following LF/blank). Independent peer found exact docs.rs package source loop followed immediately by self.resources_mut() on adjacent line whereas upstream Git source has a blank. V1 assumed trailing two LF and is permanently HOLD. V1.1 preserves package's following whitespace exactly. It transforms upstream snapshot to byte-identical Rust result as V1, and no-blank source-only alternate witness retains no blank. The Rust helper, fallback, order, fixture, arithmetic, API and native gates unchanged.
Two exact forward/reverse hunks; loop-only upstream needle ends at closing brace, no trailing whitespace. Upstream transformed text identical to V1; source-only alternate no-blank fixture transforms/reverses exactly and preserves outside whitespace. Docs.rs actual package shows immediate self.resources_mut on following line; narrowed needle matches visible loop independently. No archive download.
- Current gpui-lab/Cargo.lock blob6894835bfd86b23cb0092d4c4cc9bbc8902e6d31 confirms gpui-pre0.3.12 checksum29db89613527079737f53752eab27fb65c9a7dd94979256c65a0e590c9fd34d8 and gpui-pre-wgpu0.3.12 checksumdc76608d385f6d0dcbad44504b1bf669dac3b7d7ffa2885acdb7c1c358caf852. Both exact docs.rs crate source metadata identify Zed d2a4fb6 snapshot. Exact packaged driver source https://docs.rs/crate/gpui-pre-wgpu/0.3.12/source/src/wgpu_renderer.rs confirms record_frame calls prep then draw batches separately; preamble unique in upstream snapshot blob46f9ffdb989f09846352a18b9c74ca689bcc56fe. https://docs.rs/crate/gpui-pre/0.3.12/source/src/scene.rs exact BatchIterator comparator, sentinel and sprite ranges verified. Registry archive not downloaded/rehashed; lockfile identity only.
- Actual Android gpui-mobile pinned commit391d8b5bf9803020cf6eba09c5d0758d21fd17f5 android/window.rs blob42c3f1db588a563dec497ab194d2ca223f9c4556: PlatformWindow::draw directly hands Scene to WgpuRenderer, sprite atlas delegated. GPUI Window::paint_glyph emits Mono or Subpixel according to supported mode; paint_svg emits Mono, images and color glyphs Poly. Plain monochrome rows+SVG icons plausible single-kind stock scene; mixed device AA/emoji scenes fallback and no frequency claim.
- Old prepare_texture_bind_groups iterates full Scene::batches once to collect distinct IDs first-use order; `record_frame` later iterates same batches for draw. BatchIterator builds/sorts eight kind heads each emitted batch and consumes non-sprites as well as sprites, checking order and texture boundary. New helper runs only if zero or one nonempty sprite vector. With zero, old prep produces empty IDs for any non-sprite scene, including exotic order MAX. With exactly one sprite kind, only that vector contributes texture IDs and vector consumption order is unchanged by non-sprite interleaving; while any sprite head order <MAX, sentinel None cannot sort first, old iterator must eventually consume that sprite. Each batch of this stream groups consecutive same texture ID but does not reorder. Suppressing adjacent equal IDs then appending first distinct ID yields exact sequence in all single-kind vectors with every sprite order <MAX (including unsorted public vectors). Any sprite MAX forces unchanged old scan, and mixed sprite vectors return None before scan. Other non-sprite MAX cannot prevent consumption of any sprite head <MAX. No new sort/map/cache owner; same SmallVec capacity and exact texture ordering.
- Actual AtlasTextureId Eq/Hash includes both kind,index; same index across different kind never conflated. Old and new ordered list results identical, then existing `retain`, atlas.get_texture_info, missing removal, texture generation check and bind group creation/insert remain byte-identical and in same order. No draw loop, texture, atlas lifetime, pixel/quality, device-loss or error handling change. Empty list still retains none; unknown IDs still looked up and removed in exact order. No effect on mixed scenes except three emptiness checks, MAX rare partial scan extra cost disclosed. No false GPU throughput claim.
Independent peer verified narrow loop-only needle uniquely applies upstream and no-blank reconstructed package witness with outside whitespace unchanged; exact package archive rehash still required. Exact vector first-use for single sprite kind, mixed/MAX fallback old full scan, zero non-sprite empty list, same lookup/generation/remove/bind order and draws.

Constructed model-free one-kind scene with N visible monochrome sprites interleaved with M other quads/underlines/paths. Old preparation must consume N+M primitives and sort 8 heads for each batch+terminal; new consumes exactly N sprite rows plus 3 vector emptiness checks, no complete non-sprite traversal nor batch sorts. If 1,024 glyph sprites and 1,024 interleaved quads force 2,048 batches, old preparation visits 2,048 primitives and sorts eight heads 2,049 times; new visits 1,024 glyph rows, no sorts. Actual draw still same 2,048 batches. This is synthetic arithmetic only, not actual visible phone glyph frequency, time, memory or FPS. Plain one giant mono batch already has only two head sorts and one old contains; new per-row sentinel/equality may cost, measure ordinary. Zero-sprite scenes bypass all prepass iteration. Mixed scenes gain no speed; MAX fallback may do extra prefix scan. Retained/peak memory unchanged by design, transient work/CPU hypothesis.

## Test-only source, uncompiled
Uncompiled exact native crate helper/fixture source only; all struct field/type names read; not applied to overlay/app. Test-only direct Scene vector setup intentionally covers arbitrary ordering and sentinel; real native visible scene test separate.
```rust
// Test-only source to insert into the pinned wgpu_renderer.rs tests module.
// No GPU device or actual texture allocation required for ordered ID parity.
// Native render/generation/texture checks are separate acceptance gates.
#[test]
fn single_kind_texture_ids_preserve_stock_first_use_order() {
    use gpui::{AtlasTextureKind, AtlasTile, TileId, TransformationMatrix};
    fn id(index: u32, kind: AtlasTextureKind) -> AtlasTextureId {
        AtlasTextureId { index, kind }
    }
    fn tile(texture_id: AtlasTextureId) -> AtlasTile {
        AtlasTile {
            texture_id, tile_id: TileId(0), padding: 0,
            bounds: Bounds {
                origin: Point { x: DevicePixels(0), y: DevicePixels(0) },
                size: Size { width: DevicePixels(8), height: DevicePixels(8) },
            },
        }
    }
    fn bounds() -> Bounds<ScaledPixels> {
        Bounds {
            origin: Point { x: 0.0.into(), y: 0.0.into() },
            size: Size { width: 8.0.into(), height: 8.0.into() },
        }
    }
    fn mono(order: u32, texture_id: AtlasTextureId) -> MonochromeSprite {
        let bounds = bounds();
        MonochromeSprite {
            order, pad: 0, tile: tile(texture_id), bounds,
            content_mask: ContentMask { bounds },
            color: gpui::hsla(0.0, 0.0, 0.5, 1.0),
            transformation: TransformationMatrix::unit(),
        }
    }
    fn sub(order: u32, texture_id: AtlasTextureId) -> SubpixelSprite {
        let bounds = bounds();
        SubpixelSprite {
            order, pad: 0, tile: tile(texture_id), bounds,
            content_mask: ContentMask { bounds },
            color: gpui::hsla(0.0, 0.0, 0.5, 1.0),
            transformation: TransformationMatrix::unit(),
        }
    }
    fn poly(order: u32, texture_id: AtlasTextureId) -> PolychromeSprite {
        let bounds = bounds();
        PolychromeSprite {
            order, pad: 0, tile: tile(texture_id), grayscale: false.into(),
            opacity: 1.0, bounds, content_mask: ContentMask { bounds },
            corner_radii: Corners::default(),
        }
    }
    fn quad(order: u32) -> Quad {
        let bounds = bounds();
        let color = gpui::hsla(0.0, 0.0, 0.5, 1.0);
        Quad {
            order, border_style: BorderStyle::Solid, bounds,
            content_mask: ContentMask { bounds }, background: color.into(),
            border_color: color, corner_radii: Corners::default(),
            border_widths: Edges::default(),
        }
    }
    fn stock(scene: &Scene) -> SmallVec<[AtlasTextureId; 8]> {
        let mut ids = SmallVec::new();
        for batch in scene.batches() {
            let id = match batch {
                PrimitiveBatch::MonochromeSprites { texture_id, .. }
                | PrimitiveBatch::SubpixelSprites { texture_id, .. }
                | PrimitiveBatch::PolychromeSprites { texture_id, .. } => texture_id,
                _ => continue,
            };
            if !ids.contains(&id) {
                ids.push(id);
            }
        }
        ids
    }
    fn exact(scene: &Scene) {
        assert_eq!(
            WgpuRendererCore::single_kind_texture_ids(scene).unwrap(),
            stock(scene),
        );
    }
    let mut scene = Scene::default();
    scene.quads.push(quad(1));
    exact(&scene);
    let a = id(3, AtlasTextureKind::Monochrome);
    let b = id(1, AtlasTextureKind::Monochrome);
    scene.monochrome_sprites.extend([
        mono(0, a), mono(2, a), mono(3, b), mono(4, a), mono(5, b)
    ]);
    scene.quads.extend([quad(2), quad(4), quad(u32::MAX)]);
    scene.finish();
    exact(&scene);
    assert_eq!(stock(&scene).as_slice(), &[a, b]);
    // Public vector order, even if not sorted, does not change relative
    // order of first sprite use for a single stream below the sentinel.
    scene.monochrome_sprites.swap(0, 4);
    exact(&scene);
    // More than the inline SmallVec capacity, nonadjacent repeats.
    for i in 0..12 {
        scene.monochrome_sprites.push(mono(i, id(i, AtlasTextureKind::Monochrome)));
    }
    exact(&scene);
    scene.monochrome_sprites.push(mono(u32::MAX, a));
    assert!(WgpuRendererCore::single_kind_texture_ids(&scene).is_none());
    scene.monochrome_sprites.clear();
    let sa = id(1, AtlasTextureKind::Subpixel);
    scene.subpixel_sprites.extend([sub(0, sa), sub(5, sa)]);
    exact(&scene);
    let pa = id(1, AtlasTextureKind::Polychrome);
    scene.polychrome_sprites.push(poly(3, pa));
    assert!(WgpuRendererCore::single_kind_texture_ids(&scene).is_none());
    scene.subpixel_sprites.clear();
    scene.polychrome_sprites.push(poly(5, pa));
    exact(&scene);
    scene.polychrome_sprites.push(poly(u32::MAX, pa));
    assert!(WgpuRendererCore::single_kind_texture_ids(&scene).is_none());
}
```
- Run ordered ID parity in actual pinned GPUI/WGPU package using current Android compat overlay baseline/candidate after archive source integrity verified. Stock valid one-kind mono/subpixel/poly, zero sprites, mixed multi-stream incl different atlas kinds same index, reordered and MAX sentinel, repeated/alternating IDs, >8 texture IDs, non-sprite interleave, all empty/missing texture and stale generation/recreated atlas texture IDs. Verify identical ordered ID lookup/removal/bind group traces; unknown texture no new load/error; draw batch order and pixels unchanged.
- Native real Android/Wayland synthetic UI measurements: one ordinary mono single-batch and small mixed, large visible monochrome scroll/geometry interleave, subpixel+SVG mixed fallback, colored emoji/image mixed fallback, no-sprite chrome, stale/unknown/warm/cold textures and device loss. Measure actual prepass calls/primitive and batch counts, CPU cycles, elapsed, allocations and GPU/whole-app frame only on real hardware. Use no claims until ordinary controls show no stable adverse. No code/build executed.
No build/run/download, no app main/pins/Forge. V1 permanent HOLD.