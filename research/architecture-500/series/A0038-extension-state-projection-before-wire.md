# A0038: Проецировать необходимые поля состояния до сериализации

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Extensions 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb; Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `Desktop src/declarative/{session,manifest}.rs State; Extensions sdk/src/host.rs::take_projected_state; Context main.rs::project_session_state; Usage state consumers`

## Причина
Full config/activity/pending serialized and decoded for each package, then unused fields discarded. Existing projection limited to certain routes.

## Минимальная работа и архитектурный срез
Optional declared StateInterest: borrowed whitelist serialization at producer; legacy All. No extra fields or disclosure.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let selected = manifest.state_interest.borrowed(&state);
serialize(&selected); // absent/null and ordered keys unchanged
```

## Инварианты, зона и эксперимент
Protocol/manifest+SDK owner approval. Preserve authorization, window/session routes, optimistic config/command_result, ordered keys, absent/null, legacy full. 1/6/12 state-only packages, 1000 activity ticks, byte-exact postprojection, wire bytes/CPU/PSS.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** Model6 packages×1000 state ticks, old64KiB/new useful512B per package:375→2,93 МиБ payload cumulative before headers. Illustrative ratio only; appropriate fields/auth exact, actual payload variation unknown.
