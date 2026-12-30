# A0051: Единая классификация grapheme для fallback и emoji

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `vendor/gpui-fast-wgpu/src/cosmic_text_system.rs layout_line_no_separators, compute_run_spans, pick_covering_slot; cosmic_text_system/emoji.rs presentation_spans`

## Причина
Custom font fallback walks graphemes for coverage, then emoji presentation segments again. ASCII already skipped; target non-ASCII custom fallback only.

## Минимальная работа и архитектурный срез
One Unicode grapheme stream when segment equivalence proven; fallback selection and emoji override independently calculated, same emitted boundaries.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
for (offset, cluster) in run.grapheme_indices(true) { let slot = next_fallback(cluster); emitter.push_exact(offset, slot, emoji_override(cluster)); }
```

## Инварианты, зона и эксперимент
Vendor approval. UAX29 context-sensitive boundaries may differ when splitting; fallback old when not proven. VS15/16, ZWJ, flags, combining, typography features, miss/order/log; exact glyphs and source spans, Cyrillic/Arabic/CJK/emoji+ordinary controls; count visits/CPU.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 1M non-ASCII graphemes with custom fallback and all eligible emoji spans:2M→1M grapheme enumerations. ASCII/no fallback optimized already, no gain; UAX boundaries fallback.
