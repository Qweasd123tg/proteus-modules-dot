# A0042: Инкрементальный фронтир графа Git с диапазонами рёбер

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Extensions 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb  
**Пути:** `packages/git/src/history_data.rs::graph_rows/layout; graph.rs::Graph::add/finish`

## Причина
Full geometry rebuilt on history append; edges copied into every row and finish consumes provisional open parent lanes. Earlier #1172 metadata reuse didn't remove geometry work.

## Минимальная работа и архитектурный срез
Persistent frontier with interned CommitKey and closed edge spans, separate provisional bottom overlay; maintain legacy row adapter.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
for commit in added_page { frontier.add(commit); }
snapshot(closed_spans, frontier.provisional_overlay());
```

## Инварианты, зона и эксперимент
Extension-only first; viewport protocol later needs approval. Naïve append wrong because parent appearance changes earlier edge/lanes. Exact reference layout each page incl missing parents, ≥64 lane clipping, ties/colors/order, malformed duplicate IDs/branch fallback. 3.2k/50k commits pages100; cumulative routing CPU and held PSS; native UI separately.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** PAGE100, 32 appends to3200: Σ100×1..32=52 800 geometry commit visits→3200 frontier additions (16,5× fewer before geometry updates). Stress500 pages/50k:12 525 000→50 000 updates if permitted; reserialize old rows and provisional edge fixes excluded.
