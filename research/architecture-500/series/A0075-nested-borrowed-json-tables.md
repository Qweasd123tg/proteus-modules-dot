# A0075: Распространить заимствованную проекцию таблиц на вложенное дерево

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Extensions 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb  
**Пути:** `packages/json-render/src/main.rs Visualizations::render; inline_table.rs TableSource::project; catalog/element_tree.rs Elements::take/render_borrowed; catalog.rs check/render_root`

## Причина
Root-only typed singleton table avoids Value-per-cell, equivalent nested/multiple tables fallback to full owned Value tree.

## Минимальная работа и архитектурный срез
Validated borrowed tree projects admitted typed tables and containers through one serializer; unproved cases use existing full path.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
enum Projected<'a>{ Container{fields: Fields<'a>, children:Vec<Projected<'a>>}, Table(Vec<TableField<'a>>), Legacy(Value) }
serialize_after_full_validation(projected);
```

## Инварианты, зона и эксперимент
JSON-render scope, SDK public change approval if needed. Preserve node/depth/reachability/cycles, field diagnostics order, refs/duplicates/escapes/catalog order/filter behavior, no partial wire on error. 250KiB 1/4/20 nested wide tables, singleton/small/malformed, exact compact tree and native filter, CPU/PSS.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 4 nested100×32 tables =12800 ordinary5B borrowable cell strings, 64 000B decoded payload/~102400B raw + framing under256KiB:12800 per-cell Value+owned strings→0, replaced by borrowed field descriptors. Output same, escaped owned; no assumed Value size.
