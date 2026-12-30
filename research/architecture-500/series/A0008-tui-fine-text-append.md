# A0008: Не проверять всю форму длинного ответа на каждый токен

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** TUI ce0fb189766649bf7780018b6e11c98e517b1fb9  
**Пути:** `packages/cli-rs/crates/store/src/{messages.rs,changes.rs}; crates/tui/src/routes/session/messages/{list.rs,grouping.rs}`

## Причина
Store emits message-level CONTENT + MessageKey; list patch re-hashes all assistant parts and can refresh mounted siblings on each tail delta. Core bridge holds one assistant during full execution, so thousands of parts possible.

## Минимальная работа и срез
Add proven structural-safe dirty evidence only for nonblank existing text append; skip whole shape verification and route exactly affected row where dependency proof suffices.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
enum FineEdit { TextAppend { key: MessageKey, physical: usize, ordinal:i64 }, Whole }
// uncertified/structural/unknown change => Whole
// old Dirty consumers still receive original signal
```

## Инварианты и эксперимент
In-scope TUI changes only. Keep broad fallback for blank→visible, starts/ends, permissions, catalog/find/theme, replay, selection and plugin/media sibling dependencies. First prototype narrow exact row or none, otherwise broad sibling updates. 1k/4k tool parts +2MiB stream; visited/hash bytes, row refresh, CPU + exact native view.

## Уровень доказательства
#1302 only removed Store ID scans; this removes UI shape stage. Prototype pending.

[Нативный исследовательский diff](../fixtures/A0008/candidate.draft.patch) и [план проверки](../fixtures/A0008/README.md). Зависит от #1302; не скомпилирован и не принят.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 4096 tool parts+text, 1000 изолированных append в wide cache: shape visits 4 097 000→0; при единственной mounted text также ordinal resolution 4 097 000→1000 прямых lookup. Multiple mounted siblings fallback сохраняет их обновление; короткие <256 не меняются.
