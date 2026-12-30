# HOLD — эксперимент: убрать копию пикселей перед WGPU upload

**Не применять без нативной проверки. Не номеруется и не сливается в DOT main.** Base Desktop `4db063ba059b72011fb603abd24657a0000334ad`, SHA256 patch `9cef3951cbe3216c25bb03af7d8c58725c8431a76167b088aee129f616040ec2`. Файлы: vendor/gpui-fast/{src/assets.rs,src/platform.rs,src/window.rs}; vendor/gpui-fast-wgpu/src/wgpu_atlas.rs. Точный indexed apply/reverse уже проверен. Не менять пины, Forge или branches приложений.

## Почему
До: Window::paint_image передаёт borrowed BGRA. WGPU копирует эти байты в owned Vec до flush. Большой static кадр 4096x4096 держит лишние 64 МиБ host CPU. После: большое одно-кадровое изображение (≥4MiB) содержит Arc<Frame>, публичный opaque upload handle предоставляет только immutable bytes; BGRA WGPU очередь держит frame, не сам Arc<RenderImage>. Weak identity и eviction не продлеваются. Старый путь для small/animated/RGBA fallback, glyph/texture data. Новый интерфейс default-compatible. Remove/drop/device loss/clear/drain должны отпустить кадр.

## Синтетический эксперимент, не native WGPU
CPU6, 5+5, image 0.25.10, cached SmallVec 1.16.4 (production lock 1.16.3, **не подменялся**), mock geometry, actual Frame/pending ownership fixture.
- 4096² static: phase anon 131208→65668 KiB, HWM132164→66624 KiB, 52.04ms copy→6.54µs retain.
- 2048×1024: anon16520→8324 KiB, HWM17476→9280 KiB, 3.30ms→5.12µs.
- Exact bytes, shared pointer vs separate source, weak identity expires while pending frame survives. Harness layout 88→88 bytes RenderImage, 24→24 pending data (cached variant not pinned lock).
No actual device submission/pixel parity or total app RAM claim.

## Native acceptance, передать другому агенту для реальной видеокарты
1. Apply/check exact patch on stated source, read target AGENTS. One package at a time, CARGO_BUILD_JOBS=1.
2. From Desktop: `CARGO_BUILD_JOBS=1 ../Proteus-core/scripts/with-forge python3 scripts/test_vendor.py gpui-fast --filter large_upload_shares_pixels`; then `CARGO_BUILD_JOBS=1 ../Proteus-core/scripts/with-forge python3 scripts/test_vendor.py gpui-fast-wgpu --full` (ensure headless-renderer fixture; exact test `large_bgra_image_shares_pending_pixels_until_flush_or_remove`).
3. Actual RX/Vulkan and alternate/software: open same 4096² PNG alpha gradient, distinct R/B bars and transparent nonzero RGB, compare native pixels over contrasting backgrounds, same dimensions/alpha/premultiplication/quality. Bgra8Unorm shared pointer, forced Rgba8Unorm old swizzle and owned pointer. Texture hit no duplicate upload; partial alpha.
4. Remove before flush, queue empty/no stale writes to reused tiles; after before_frame and submit exact texture output. Clear/recover device while pending; ensure pending refs dropped and new texture generation renders correctly. Close viewer/drop bitmap before flush: Weak<RenderImage> expires, frame survives only pending; cancel/flush/atlas drop releases it.
5. Small and animated routes untouched, glyph throughput/struct size union checked on production features. Exact native parity; 3–5 alternating release pairs, phase peak PSS/anon and frame time, GPU VRAM/staging separately. Reject regression, don't count before native verification.
