# A0009: Виртуализировать вложенные группы по реальной видимости

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** TUI ce0fb189766649bf7780018b6e11c98e517b1fb9  
**Пути:** `packages/cli-rs/crates/tui/src/routes/session/messages/list.rs; grouping.rs::children (~1173)`

## Причина
Top-level virtualization treats an expanded group as one indivisible row; group children build/update all nested tool/diff/Markdown widgets although many are offscreen.

## Минимальная работа и срез
One flattened display row stream with stable GroupId/ChildKey, virtualized headers and leaves; preserve data ownership independent of widgets.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
enum DisplayRow { GroupHeader(GroupId), Member(GroupId, PartKey), Message(RowKey) }
mount(visible_range.with_overscan());
```

## Инварианты и эксперимент
No new protocol. Keep sticky headers, pending states, find/selection/copy, disclosure animation, scroll anchoring, group running status and viewport sizing. Test 1k/4k mixed tools and expand/scroll/collapse; count actual mounted widgets, frame CPU and PSS; device/headless parity.

## Уровень доказательства
Distinct conditional UI architecture, not accepted yet.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** Раскрытая группа 4096 child widgets, viewport40+120 overdraw: 4096→≤160 (−96,1% mount/refresh count), excludes sticky/pending exceptions. При 20 детях профит≈0; байты/CPU только native.
