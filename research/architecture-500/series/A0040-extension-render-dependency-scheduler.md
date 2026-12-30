# A0040: Не вызывать callback расширения при неизменных входах

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Extensions 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb  
**Пути:** `Extensions sdk/src/host.rs::render_all_from/render_view/session_update; sdk/src/host/views.rs::render_matching_views; Usage/Context/Plan manual guards`

## Причина
Visible session views callback even unrelated revisions; callback retires/re-registers HTTP readers. Packages implement ad hoc guard repeatedly.

## Минимальная работа и архитектурный срез
Opt-in declared dependency mask and immutable revision tuple, effect reconciliation only on subscription changes; pure projection only on relevant dirty.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
struct RenderInputs { state:u64, entries:u64, prefs:u64, route:u64, io:u64, event:u64 }
if mask.intersects(changed) { render_pure(); }
```

## Инварианты, зона и эксперимент
SDK API owner approval; legacy all callbacks unchanged, explicit render/action/error/rehost/hidden, IO completion wakes same subscribers, preferred-first context order and callbacks with effects. 6 surfaces mixed events; callbacks/HTTP churn/wire/CPU and exact visible results.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 6 visible callbacks×1000 admitted ticks with one real dependent:6000→1000 attempts (−83,3%). Existing render-key early exits reduce actual baseline; only actual side-effect churn removed.
