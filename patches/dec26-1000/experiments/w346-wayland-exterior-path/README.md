# HOLD — Wayland scroll surface: не копировать геометрию доказанно внешних путей

**Не применять/не сливать до реальной нативной проверки. Не номеруется.** Base Desktop `4db063ba059b72011fb603abd24657a0000334ad`. Strict apply/reverse, SHA256 `8d950a0d1dfcb6419ac905afce2df6657ca2bd89167c9206eb6ddd3c2a0947f9`.
Файлы vendor/gpui-fast/src/fast/scroll_surface.rs 689af8400bc5308b85c0befb3c8d19e6c43ec06f→9322fb8ea617efaf184b826b0c526eb3d3e541b6, vendor/gpui-fast/src/path_winding.rs 8352e81d2f044774dca124758c34b7f6526c9373→42cbe04e4dad23fbcfc5eec69e91fbe15e6d0376, vendor/gpui-fast/src/scene.rs 0aebf9e25c73cef178920e52c3673548472120e0→095cd08e56d0c900bdf8d156abcca829d0a761fe. (Точные пути — индекс patch.) No pins/Forge/app branches.

## Гипотеза
Wayland scroll_surface invokes scene.cropped_scroll_surface: stock translates every exterior path, cloning tile and curve arrays. Conservative route preserves primitive/path order, bounds, paint, content mask, layer markers and operation indices; only use empty translated geometry for exterior paths if actual translated tile vertices, finite ordered mask and strict ≥4 device pixel separation prove all pixels are outside the crop. Threshold ≥256KiB to keep ordinary icon paths stock. Rounded clip compiler uses fragments, not a hidden intermediate target; shader clamp can only narrow/degenerate finite ordered tiles. Source bound alone does not authorize omission. This is pending native proof.

## Изолированный эксперимент
CPU6, 5+5 pairs, actual extracted PathTiles methods and matching struct shapes, mock geometry (not native GPU):
- 4096 tiles +131072 curves: anon10840→5484KiB, HWM11860→6504, 4.264→0.026ms translation.
- 16384 tiles +1M curves: anon80060→40096KiB, HWM81068→41116, 24.315→0.116ms. Tile-only16k anon1932→1032KiB.
- Crossing guard old retained exact geometry, anon10836 both, timings noisy. Small 1tile/4curve 8×500k pairs CPU outside128→128ns, inside127.55→127.99ns.
No claim of full application or native pixel parity; frequency of these huge **exterior** paths unknown.

## Native verification for first agent
1. Apply to exact Desktop source and read AGENTS. CARGO_BUILD_JOBS=1. From Desktop run `CARGO_BUILD_JOBS=1 ../Proteus-core/scripts/with-forge python3 scripts/test_vendor.py gpui-fast --filter fast::scroll_surface::tests`, then gpui-fast-wgpu and gpui-fast-linux --full when needed. Added `cropped_exterior_paths_keep_orders_and_paint_metadata` and `exterior_guard_keeps_touching_fractional_and_nonfinite_rectangles`.
2. Actual Wayland RX/Vulkan ensure draw_scroll_surface admitted (opaque viewport marker, exterior key stable). Screenshots before/after at 1x, 1.5x, 2x, large exterior paths (>256KiB geometry) in header/sidebar. Paths touching 0.5–4px AA, crossing all four edges, inside or overlapping. Rounded+rectangular clip masks, nested layer markers, translucent fill/stroke, colored background. Exact identical target pixels especially edges and layer overlaps.
3. All-exterior-only batch with zero tiles/curves, no GPU validation errors; resize/reopen/replay/device loss. Original scene untouched; compare cropped operation count/orders/bounds/clips and only proven exterior payload zero. Ensure near-edge/nonfinite/reversed coords fallback.
4. Actual release 3–5 alternating pairs measure phase CPU/anon/PSS and full frame+VRAM separately. Verify realistic frequency and no performance regressions. HOLD until then.
