# A0050: Обход шрифтовых диапазонов одним монотонным курсором

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `vendor/gpui-fast-wgpu/src/cosmic_text_system.rs (939abb24…) layout_line_with_separators, shape_segment, clip_font_runs`

## Причина
Each paragraph segment restarts clip_font_runs scan from first item despite monotonic segments; multiple runs+separators cause repeated visits.

## Минимальная работа и архитектурный срез
Carry cursor across ordered ranges; existing no-separator fast path and nonmonotonic fallback unchanged.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let mut cursor = RunCursor::new(font_runs);
for range in paragraph_segments(text) { shape_segment_exact(text, range.clone(), cursor.clip_next(range)); }
```

## Инварианты, зона и эксперимент
Vendor owner approval. Preserve half-open UTF8 bytes, zero/straddling runs, Bidi, exact glyph/font/advance/baseline. Native mixed direction/separator tests, 10–10k runs and paragraphs, ordinary single/no-emoji controls. Verify actual multi-run producer frequency.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 1000 monotonic segments×10 runs, 10k source runs: from-start clip≈5 005 000 visits→~10–11k cursor visits (~500× fewer this loop). Actual one-paragraph/default unchanged; glyph parity and runtime profile required.
