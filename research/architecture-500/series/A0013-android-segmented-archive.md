# A0013: Не сдвигать всю историю при добавлении страницы

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** Android 11f74d3392d860ec3059b56e142a620bb7694d55  
**Пути:** `gpui-lab/src/session.rs:~1950–2010 archive prepend and projected Row raw indices`

## Причина
Prepending a page shifts existing indices and Vec splice; prior stable-origin+VecDeque approach HOLD due per-lookup/ordinary-stream overhead, so don't repeat.

## Минимальная работа и срез
Flat ordinary live path; large archive uses immutable pages/projected runs with local positions, one translation per visible run, stable keys.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
enum Projection { Flat(Vec<Row>), Archive(VecDeque<PageRun>) }
// prefix/offset index only for pages, resolve once per visible run
```

## Инварианты и эксперимент
Must preserve ListState measurements, seam merge, prior row identity, anchor, page boundaries, exact ordering and selection. Device 5k/50k cold prepend and warm scroll, small/live tail controls. Arithmetic only: singleton 50k/100 pages ~12.5M old index touches today, actual workload depends on groups.

## Уровень доказательства
Distinct segmented proposal, earlier global offset regression retained as negative evidence.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 50k singleton rows с initial/page100: 100×Σ(1..499)=12 475 000 старых index writes→≈0 (49 900 новых rows требуются); 5k:122 500→0. При 40B row ~476 МиБ aggregate logical writes в stress, не PSS. Page descriptors/lookup extra; small live flat.
