# A0023: Не пробовать все заведомо непригодные листы атласа

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `vendor/gpui-fast-wgpu/src/wgpu_atlas.rs:417–454 allocate`

## Причина
Newest-to-oldest tries every compatible sheet; fragmentation can produce repeated failed etagere allocations.

## Минимальная работа и архитектурный срез
Certified free-space candidate index/size buckets; if cannot prove impossible, use exact original search.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let candidates = atlas.free_space_candidates(request);
for sheet in candidates.with_exact_fallback() { try_allocate(sheet); }
```

## Инварианты, зона и эксперимент
Vendor approval. No false negatives; preserve eviction/growth/color format/placement generation and exact draw correctness. Test 1/8/64 sheets with mixed sizes/churn; attempts, allocations, GPU pages, CPU; small ordinary overhead.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 64 matching atlas sheets,63 proven unfit: ≤64 allocator attempts→1. Extra index maintenance and exact placement fallback remain, no CPU estimate from comparison count alone.
