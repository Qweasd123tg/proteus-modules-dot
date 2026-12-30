# A0019: Один ABI Changed на все потребители одного flush

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** TUI ce0fb189766649bf7780018b6e11c98e517b1fb9  
**Пути:** `packages/cli-rs/crates/tui/src/plugins/host.rs:594 changed; frame/mod.rs; routes/session/mod.rs; sidebar; prompt/editor; home/plugin`

## Причина
Each mounted plugin consumer separately rebuilds owned ABI Changed buffers from same session/message/location dirty log.

## Минимальная работа и архитектурный срез
Build once per immutable sync invocation or revision, pass borrowed shared result to all consumers; zero build if nobody consumes.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let changes = OnceCell::new();
for slot in slots { slot.sync(changes.get_or_init(|| project_abi(&dirty))); }
```

## Инварианты, зона и эксперимент
No plugin ABI change. Preserve callback order, reentrant new revisions, scope/authorization, dynamic dependencies and no stale shared projection. Ten mounted slots, 200 session changes, callback payload/order exact; allocations/CPU and zero consumers control.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 4 visible plugin sync consumers ×200 distinct changes: ABI build4→1, lookup/copy pairs800→200; callbacks and emitted content unchanged. One consumer no gain; no-consumer already zero where proven.
