# A0007: Развязать обновление строки и большого Chat entity

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `src/ui/chat/thread.rs:101–126; src/ui/chat/view.rs:280; src/ui/chat/tool_row/elapsed.rs`

## Причина
Mounted rows read/render broad Chat entity and can receive unrelated invalidations. Assistant tail direct path already exists and elapsed has keyed view, so don't repeat them.

## Минимальная работа и срез
Row-level semantic/layout revisions and mounted-only row owners; unrelated settings/feedback/status no longer trigger content build unless actual dependency changes.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
struct RowRevisions { content: u64, geometry:u64, paint:u64, actions:u64 }
notify_only_dependents(changed_revision); keep_global_fallback();
```

## Инварианты и эксперимент
Allowed app-level research; no vendor/editor edit. Preserve raw selection, history anchors, group disclosure, action/permission state, theme/font/width invalidations. Count actual render_row/layout/shaping with 200 resident/20 visible rows and unrelated state changes, native frame p95. Reject if subscriptions add more cost than removed.

## Уровень доказательства
Existing window bounded; no promise proportional to all chat history.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 20 mounted rows×100 unrelated Chat events: ≤2000→0 обновлений непричастных строк (100 если одна реально зависима), только на доказанном источнике invalidations; tail fast route уже исключён.
