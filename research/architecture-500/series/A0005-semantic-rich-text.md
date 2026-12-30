# A0005: Убрать HTML как внутреннюю промежуточную форму

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243; Extensions 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb  
**Пути:** `Extensions packages/markdown-render/src/inlines.rs::render_prose; Desktop src/ui/extensions/declarative/rich_text.rs; vendor/gpui-base/src/text/state.rs; vendor/gpui-base/src/text/format/html.rs`

## Причина
Certified plain/styled Markdown becomes HTML then cleanup/minify→html5ever DOM→compact native BlockNode. Several representations exist solely to pass between stages.

## Минимальная работа и срез
For exact proved semantic subsets, send generic styled runs/paragraphs directly; HTML fallback for complex unsupported GFM.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
enum RichContent { Runs(Vec<TextRun>), LegacyHtml(Arc<str>) }
// stable public primitives, never expose GPUI internal AST as protocol
```

## Инварианты и эксперимент
Requires protocol/SDK/vendor owner approval. Preserve styled text, math, links, selected/copy text, accessibility/focus, complex tables/footnotes/escaping/theme fallbacks. Compare byte-identical semantic document and native pixel/selection behavior, parse cycles and PssAnon on cold old history and live stream.

## Уровень доказательства
Eliminates intermediate HTML work only where equivalence established, not a universal HTML removal claim.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 10 000 простых параграфов по100B: HTML source 1 070 000 B (с тегами)→1 000 000 B semantic text + описатели. При 100 параграфах/блок 100 минификаций/DOM→0 на доказанном подмножестве. Описатели могут быть дороже сэкономленных70KB; CPU/RAM надо измерить.
