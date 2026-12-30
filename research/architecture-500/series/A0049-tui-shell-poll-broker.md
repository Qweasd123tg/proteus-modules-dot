# A0049: Объединять идентичные незавершённые запросы вывода shell

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** TUI ce0fb189766649bf7780018b6e11c98e517b1fb9  
**Пути:** `packages/cli-rs/crates/tui/src/routes/session/messages/shell.rs:145–191; tools/shell.rs:211–259; dialogs/shell_output.rs:233–308; routes/session/shell_output.rs:58–125`

## Причина
Each live shell row/dialog owns cursor and poll; same exact page can be concurrently fetched twice.

## Минимальная работа и архитектурный срез
Broker by server generation, location, shell ID, cursor and limit. Share only identical in-flight page reads; distinct raw/stripped tails remain private.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let request = broker.join_or_start((generation, location, shell_id, cursor, limit));
apply_exact_per_view(request);
```

## Инварианты, зона и эксперимент
No freshness cache/forced convergence. Preserve foreground/expanded rules, raw escape and strip semantics, per-view limits, final drain, ID/location. Same shell row+dialog,20 simultaneous and staggered windows, exit/out-of-order; RPC bytes and copy/screen parity.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** **Коррекция / HOLD:** ordinary shell row limit1 048 576 UTF16 units vs dialog65 536, exact keys differ =>2→2 requests. Only identical overlapping aliases (unproven reachability) 20 rounds40→20 and64KiB ASCII response2,5→1,25 МиБ cumulative. Do not merge different contract to force win.
