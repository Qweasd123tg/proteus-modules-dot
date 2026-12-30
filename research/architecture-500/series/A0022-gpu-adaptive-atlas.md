# A0022: Начальный атлас по занятой площади, а не фиксированный большой лист

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `vendor/gpui-fast-wgpu/src/wgpu_atlas.rs:117–122,459–476`

## Причина
Hardware first atlas sheet 1024²; 512² compact only CPU adapter. Small native chat may pay capacity largely unused.

## Минимальная работа и архитектурный срез
Lazy choose smaller initial sheet when admitted glyph demand permits; grow or spill using existing allocator as needed.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let side = if initial_small_occupancy_proven {512} else {1024};
allocate_sheet(side); // exact existing fallback
```

## Инварианты, зона и эксперимент
Vendor approval required. Cold Latin/Cyrillic/emoji and dense font scenes on real GPU, track texture capacity/occupancy/binds and frame CPU, pixel parity. Per RGBA sheet capacity 4→1MiB theoretical only, not PSS/VRAM result; watch extra pages.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** RGBA 1024² sheet logical capacity4→1 МиБ at512² (R8:1→0,25 МиБ). Not physical VRAM/PSS; may need more sheets/binds, dense controls.
