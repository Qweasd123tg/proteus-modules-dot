# A0074: Стабильный индекс порядка каталога моделей при смене выбора

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Extensions 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb  
**Пути:** `packages/model/src/settings.rs visible_offers/order/order_models/model_catalog (f2f69866…); popup.rs grouped_options (5e2b2956…)`

## Причина
Each popup groups/dedups all routes, resolves titles, sorts by provider and builds options even when pending/selected route alone changed.

## Минимальная работа и архитектурный срез
One immutable catalog ordering/index per exact config and preferences generation; selected/pending state projected separately; no new full catalog copy.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let rows = index.filtered_ordered(catalog_generation,prefs_generation);
serialize(rows.iter().map(|row| row.with_selected(selection)));
```

## Инварианты, зона и эксперимент
Model extension scope. Preserve first duplicate/provider collisions/custom/numeric ordering, hidden/selected effort, cross-window prefs, malformed entries. No stale action acceptance; preview/legacy route unchanged. 10/1k/10k routes,1–6 windows×100 selection ticks, exact option bytes/actions and PSS/CPU.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 1000 routes×6 windows×100 selection-only renders same catalog/prefs:600000 grouping/filter/dedup visits→6000 once (100× for grouping), options serialization600k still; retained index and invalidations cost.
