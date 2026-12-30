# A0037: Топология боковой панели не должна пересобираться при каждом paint

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `src/ui/panels/sessions.rs:309+ render_sessions_at; src/sessions.rs:373 arrange_with_limits; src/conversations.rs:101 CatalogRows`

## Причина
Each render recomputes inclusion, parent graph, ancestry, sibling and project sorting even with identical catalog/marks. Materialization limit doesn't avoid whole topology pass.

## Минимальная работа и архитектурный срез
Retain indexed topology on immutable catalog owner + mark/order generation. Small visibility/search/animation projection separately; no duplicate catalog backing.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let topo = cache.for_catalog(catalog.identity(), marks.rev(), || build_topology(catalog));
render_visible(topo, local_view_state);
```

## Инварианты, зона и эксперимент
App-level scope. Preserve collapsed/active root, archived splits, shortcut/manual order, query ancestry, reveal/anchor/UUID/path identity, retire obsolete catalog. 5k/50k catalog, 60 fold frames and hover/title updates; visits/scratch/frame p95, 10-row control.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 50k unchanged catalog entries ×60 paints: 3 000 000 entry-visits per topology pass→50 000 once, 60× fewer repeated visits; visible geometry/slots still needed, extra index owner.
