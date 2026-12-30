# A0043: Разделить перечитывание директорий и построение видимого дерева

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Extensions 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb  
**Пути:** `packages/files/src/main.rs::panel_inputs; tree.rs::Project::visit_lines`

## Причина
Every unchanged Git/timer/selection poll calls visit_lines rebuilding heads and visible flatten; directory read priority/lookahead/prune mixed with row projection.

## Минимальная работа и архитектурный срез
Independent listing/revalidation queue and layout epoch from exact listing replacement, expansion/fold/prune/truncation/root. Reuse retained body and row ID index when projection unchanged.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let changes = project.settle_reads(..);
if changes.affects_projection() { project.rebuild_dirty(..); }
rows.with_selection(id);
```

## Инварианты, зона и эксперимент
Extensions only; no server/watcher change. Exact fold/lookahead/expand limits, open ancestor priority, read/error/pending/truncated behavior, local mutation/reveal/aliases and action ordering. 8192 rows,32 dirs,100 unchanged polls vs subtree mutation; rows visited/HTTP sequence/CPU/PSS exact. Avoid double retention.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 8192 visible rows ×100 unchanged polls:819 200 projection visits→0 subsequent rebuilds (8192 initial same). Directory revalidation/effects unchanged; projection/index memory trade.
