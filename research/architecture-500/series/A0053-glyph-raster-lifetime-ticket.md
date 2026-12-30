# A0053: Ограничить временное владение растровым глифом точным запросом

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `vendor/gpui-fast-wgpu/src/cosmic_text_system.rs pending_glyph_images, raster_bounds/rasterize_glyph; vendor/gpui-fast/src/text_system.rs rasterize_glyph_with_bounds; fast/glyphs.rs,window.rs`

## Причина
Cold raster_bounds can insert full image into global pending map, later consumptive atlas callback removes. Potential orphan if no consume; source doesn't demonstrate retained growth.

## Минимальная работа и архитектурный срез
Instrument actual insert/remove bytes and orphan paths first. If proven, use scoped ticket owning transient image only until consume/drop; keep bounds cache.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let mut ticket = prepare_glyph(params)?;
let bounds = ticket.bounds(); atlas.get_or_insert_with(key, || ticket.take_or_render())?;
```

## Инварианты, зона и эксперимент
Vendor approval; possibly platform.rs trait change requires extra coordination. Cross-window/concurrent bounds, atlas hit/miss, no duplicate render, mutation/generation/errors. Actual scroll/resize/scale switching, pixel parity, bytes after idle; HOLD absent retained growth.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** If actual trace proves1024 unconsumed64² BGRA pending glyphs:16MiB retained pixel payload→0 after request scope. If no orphans,0→0. Atlas/raster failure semantics still unchanged.
