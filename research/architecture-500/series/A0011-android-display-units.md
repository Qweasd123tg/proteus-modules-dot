# A0011: Плоские виртуальные display units внутри больших сообщений

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** Android 11f74d3392d860ec3059b56e142a620bb7694d55  
**Пути:** `gpui-lab/src/ui/transcript.rs:1013,1400–1538 tools,1707–1826 answer/rich_answer; gpui-lab/src/session.rs archive spans; gpui-lab/src/markup.rs Cache`

## Причина
Android windowing per row/chain; one expanded chain or long rich answer builds every child/table cell/block, even invisible. Large answers >128KiB intentionally not kept in markup cache.

## Минимальная работа и срез
Separate immutable semantic content from display units keyed by stable message+group+block revision and measured geometry; one virtual list, no nested scrolling.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
enum DisplayUnit { Header(GroupKey), Tool(GroupKey,ToolKey), AnswerBlock(MessageKey,BlockKey) }
let units = build_semantic_plan(...); mount_visible(&units);
```

## Инварианты и эксперимент
Device ListState proof required before product change; start completed historical group; preserve anchors, selection, copy/actions, animation, disclosure, width/theme/page seams. Use 5k/50k history and 1k/5k expanded tools; actual mounted counts, native p95 and PSS.

## Уровень доказательства
Source-proven conditional work, not a measured saving.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 1 открытая 5000-tool chain, 30 видимых+overscan display units: build/layout 5000→30 (−99,4% unit visits). При 1000→30 (−97%). Не удаляет raw history; условные 40B/unit добавляют≈195 КиБ plan 5k.
