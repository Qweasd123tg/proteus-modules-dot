# A0024: Пакетная загрузка новых глифов вместо мелких GPU операций

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `vendor/gpui-fast-wgpu/src/wgpu_atlas.rs:546–588 upload_texture/flush_uploads`

## Причина
One queue.write_texture for each pending glyph tile, even same sheet; backend may already batch; profile before deciding.

## Минимальная работа и архитектурный срез
Use bounded staging for many regions and explicit per-region copies; no full atlas mirror or unaffected texels transferred.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
if tiles.len() >= threshold { stage_bounded(tiles); copy_regions(); } else { original_write_texture(); }
```

## Инварианты, зона и эксперимент
Vendor approval. Preserve row alignment, color/padding/generation, cancellation, order and GPU fences. Cold glyph-heavy scroll, small/warm controls: bytes/padding/write/submit CPU/pixels, watch backend existing coalescing.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 256 glyph tiles16² R8 =64 КиБ useful: 256 queue.write_texture calls→1 staging write+256 copy regions. 256B padded row pitch may increase staging64 КиБ→1 МиБ; HOLD if extra bytes negate calls.
