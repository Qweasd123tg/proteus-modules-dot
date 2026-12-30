# A0003: Одна цепочка роста текста вместо копирования всего префикса

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243; Extensions 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb  
**Пути:** `Desktop src/transcript/text_run.rs; src/ui/chat/replies.rs; src/ui/extensions/declarative/{content.rs,view.rs,runtime.rs}; Desktop src/declarative/protocol.rs; Extensions sdk/src/host.rs`

## Причина
Current live delta run grows contiguous Arc<str>; render queue already detects append by comparing full prefix and sends complete RenderContent.source. One accepted append can copy, compare and serialize old text three times.

## Минимальная работа и срез
Retain source chunks or rope until settlement; a receiver with acknowledged base needs only new bytes, not earlier text.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
enum ContentEdit { Full { rev: u64, source: Arc<str> }, Append { base: u64, rev: u64, offset: usize, bytes: Arc<str> } }
// negotiate; send Full on mismatch, rehost, edit or legacy peer
```

## Инварианты и эксперимент
Protocol/SDK boundary needs user approval before implementation. Preserve exact final content, selection/copy, UTF8 offsets, line/state/theme/context generation, backpressure and full-resync. Compare wire bytes, source copies, PssAnon, CPU & native p95 for 32KiB/1MiB/4MiB streams; 128/512B chunks, equal admitted updates, replace controls.

## Уровень доказательства
Source-proven full prefix flow, theoretical O(sum(prefixes))→O(new bytes) after verified base, no measured app factor.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** Финальный источник 1 МиБ, 32 реально допущенных равных render-записи: ∑prefix 16,5→1 МиБ; 256 записей 128,5→1 МиБ (1,496 МиБ при одном full resync вместо append #128). 32 КиБ/64 записи: 1 064 960→32 768 B. Один write не выигрывает. Это суммарные raw source bytes, не wire/PSS/CPU; Arc::clone не глубокая копия.
