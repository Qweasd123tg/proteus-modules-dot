# A0012: Отделить изменения chrome/status от транскрипта

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** Android 11f74d3392d860ec3059b56e142a620bb7694d55  
**Пути:** `gpui-lab/src/session.rs::Thread::replace_and_measure (571–753); gpui-lab/src/ui/link.rs:547–579; gpui-lab/src/ui/transcript.rs:803–829,951–973`

## Причина
Snapshot handling always calls replacement, projection and finish work; already existing stable_rows and Activity separation give a proof path when transcript geometry/actions are unchanged.

## Минимальная работа и срез
Emit typed impact while existing exact validation runs. Skip full projection on certified unchanged state, retain pager remeasure/anchor first; no second broad scan.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
struct ApplyImpact { geometry:bool, rows:bool, actions:bool, chrome:bool }
if exact_same_projection && safe_controls { retain_plan() } else { rebuild_plan() }; run_effects_always();
```

## Инварианты и эксперимент
Keep busy/run_id, thinking, queue controls, cursor/clipped, details/disclosures, Activity predecessor, auth/completion/deferred/prefetch, forms/draft. Device animation and ListState checks; stable 5k/50k snapshots vs ordinary live append/page changes. No external protocol change.

## Уровень доказательства
Research draft; first limited projection-only skip, not blanket cx.notify suppression.

[Узкий вариант draft patch](../fixtures/A0012/projection.draft.patch), [источник модели](../fixtures/A0012/model.rs). 120032 сравнения модели, извлечённой из Rust, без расхождений; нативная сборка/замеры Android не проводились. Ожидаемый выигрыш обычного варианта скромный; более сильная проверка геометрии требует устройства.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 100 точных стабильных non-Activity snapshots: narrow draft projection calls 100→0, Thread/effects/finish measuring остаются. Old already often reprojects только хвост; no 50k→0 claim. 120032 model parity, device ListState/CPU ещё не проверены.
