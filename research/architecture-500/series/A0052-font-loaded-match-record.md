# A0052: Стабильные параметры шрифта хранить рядом с LoadedFont

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `vendor/gpui-fast-wgpu/src/cosmic_text_system.rs LoadedFont(~86), font_match_properties(~428), prewarm_fonts(~453), layout_line_no_separators`

## Причина
Each run resolves db.face then recreates family SharedString, features and match attributes. Some metadata invariant to loaded font identity.

## Минимальная работа и архитектурный срез
Store immutable stable match record with loaded font/generation; request-specific synthetic italic/weight/features computed exactly in one locked shaping call.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
struct StableMatch { family: SharedString, stretch: Stretch, base_style:Style }
let attrs = font.match_record().attrs_for(id, current_style, requested_features);
```

## Инварианты, зона и эксперимент
Vendor approval. add_fonts generation, variable weights/features, fallback, synthetic twins, cache/log error precedence. Native fonts and repeated highlighted code style spans, exact glyphs, lock time, shape CPU/PSS; reject if merely Arc clone savings or extra resident data.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 50k runs/8 stable FontIds: db-face+family materializations50k→8, per-line attrs remain. If24B family bytes ~1,2MB cumulative transient copies→192B; not retained memory or measured time.
