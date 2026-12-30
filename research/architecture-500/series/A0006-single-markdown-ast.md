# A0006: Один авторитетный разбор Markdown вместо повторных парсеров

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** Extensions 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb  
**Пути:** `packages/markdown-render/src/fences.rs::{parse_tree,routing_tree,route_tree_from}; packages/markdown-render/src/inlines.rs::{compile,inline_spans}`

## Причина
Routing parses mdast then discards non-code roots; rendering parses original slices again; math inline logic may parse once more. Routing options intentionally differ from full GFM, so naïve reuse is wrong.

## Минимальная работа и срез
One canonical AST for admitted complex sections, consumed by routing and semantic projection; certified existing fast paths and global references fallback retained.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
let ast = parse_canonical(source, options)?;
let plan = route_and_project(&ast, source, &capabilities)?;
// fallback existing pipeline for unproved constructs
```

## Инварианты и эксперимент
Don't change markdown dependency pins or implement incomplete GFM. Source-level prototype in renderer scope; typed semantic output A0005 requires owner approval. Corpus including references, footnotes, fenced code, math, invalid input, CRLF, Unicode, error parity. Measure parse calls, copied bytes, time/PSS of cold open and stream.

## Уровень доказательства
A separate parser-stage hypothesis; no benchmark or implementation claimed.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 1 МиБ complex Markdown: при двух доказанных полных parse passes счётчик input-pass 2→1 МиБ; при отдельном доказанном math проходе 3→1. Канонический AST может быть тяжелее, existing fast+fallback неизменны.
