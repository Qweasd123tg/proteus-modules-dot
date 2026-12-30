# A0002: Не перезагружать неизменившиеся массивы GPU

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `vendor/gpui-fast/src/fast/layers/scene.rs; vendor/gpui-fast-wgpu/src/fast/frame.rs (286,468–519); vendor/gpui-fast-wgpu/src/fast/layers/tile_cache.rs`

## Причина
Existing retained paint/layer and tile caches, instancing and single staging upload are valuable. Frame assembly still collects and writes all participating instance arrays; stationary scene + one small changed indicator may resend unchanged data.

## Минимальная работа и срез
Stable raster scene generation should reuse already uploaded spans. Only modified spans and command/visibility changes require transfer.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
match scene_generation { unchanged => reuse_span(), changed => write_dirty_spans(), unknown => rebuild_full() }
// compact/retire spans with GPU fence/generation, not extra full CPU scene cache
```

## Инварианты и эксперимент
Vendor owner approval before edits. Measure actual upload bytes, command count, CPU/GPU p95, PSS/VRAM on same long chat; resize, theme, layers, alpha, paths, masks, z-order, device loss and old frame parity. Don't trade doubled GPU residency for small transfer win.

## Уровень доказательства
BamboUI retained damage guide https://bamboui.art/docs/guides/retained-updates/; hypothesis from current source.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** Модель 20 000 instances×128 B/кадр=2,44 МиБ → 200 изменившихся×128 B=25 КиБ, −99% загрузки при доказанных неизменившихся spans. Все dirty 2,44→2,44 МиБ. Удержание GPU spans и метаданных измерять отдельно.
