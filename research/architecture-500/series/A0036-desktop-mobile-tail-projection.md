# A0036: Переиспользовать неизменный мобильный хвост при смене метаданных

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `src/ui/chat/mobile/projection.rs:323,1108–1225 follow; crates/remote/src/wire.rs:51 State; crates/remote/src/lib.rs Updates::publish`

## Причина
Title/quota/initial usage marks publication changed and reconstructs queue, tail rows/details/offers even with same transcript.

## Минимальная работа и архитектурный срез
Immutable authorized per-viewer tail projection keyed by exact inputs; compose fresh metadata only. Existing full wire JSON remains byte-compatible.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let tail = projected_tail.get_or_rebuild(&exact_row_inputs);
publish(StateView { metadata, tail: tail.clone() });
```

## Инварианты, зона и эксперимент
No Android/contract wire change; public type/API change requires review. Preserve viewer/session permissions, queue/context/history cursor, details, tool registrations, budget, latest-value watch; revoke/reset retire. 100 rows near text budget, quota/title changes, live/settle controls; exact wire, duplicate retention, allocations.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.
