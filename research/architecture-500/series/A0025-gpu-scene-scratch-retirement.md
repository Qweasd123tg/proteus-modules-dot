# A0025: Не удерживать рабочую арену исключительной большой сцены

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `vendor/gpui-fast/src/fast/scene.rs:27–53,276–281 gather`

## Причина
Gather copies primitive records into scratch arrays and retains capacity across frames, including large one-off scenes.

## Минимальная работа и архитектурный срез
For proven outlier, compare safe in-place order permutation versus releasing scratch only at explicit scene retirement; keep ordinary reusable path.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
if retired_scene && scratch.capacity() > retained_budget { scratch = Vec::new(); }
// in-place permutation only if order/ties proved equivalent
```

## Инварианты, зона и эксперимент
Vendor approval. Separate two alternatives in experiment, not simultaneous magic. Preserve stable primitive draw order/ties and pixel parity, dense/sparse/sorted scenes, peak and settled PSS_Anon/CPU; no per-frame shrinking or unsafe reorder.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 100k primitives×112–168 B second scratch copy10,68–16,02 МиБ→0 extra primitive buffer in safe in-place outlier path; index ~0,38 МиБ stays. Retire-only alternative lowers idle scratch, measure CPU locality/PSS.
