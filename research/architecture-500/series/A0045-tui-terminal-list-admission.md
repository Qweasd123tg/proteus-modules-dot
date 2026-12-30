# A0045: Один запрос списка терминалов на поколение сессии

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** TUI ce0fb189766649bf7780018b6e11c98e517b1fb9  
**Пути:** `packages/cli-rs/crates/tui/src/terminal/mod.rs:200–299`

## Причина
Every add/remove/title update starts full list RPC and revision only rejects stale results after expensive request.

## Минимальная работа и архитектурный срез
Per session one in-flight list with dirty trailing read if newer event during flight; callbacks retain causal fences, reconnect clears epoch.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
struct ListRead { epoch:u64, in_flight:bool, follow_up:bool, callbacks:Vec<Waiter> }
mark_dirty_or_start(); on_complete_then_follow_up();
```

## Инварианты, зона и эксперимент
No dropping causally needed reads. 100 title changes with delayed response and add/remove after first request, selection/toast/error/reconnect/callback order; exact final list and RPC count, ordinary one event latency.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 100 list invalidations same already-listed session during first request, one trailing: HTTP starts100→2; 100 entries×128B assumed ->1,28 MB→25,6 KB response payload excl headers. Sequential quiet100→100.
