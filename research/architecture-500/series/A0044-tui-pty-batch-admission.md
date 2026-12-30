# A0044: Принимать последовательность PTY-данных одним обновлением

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** TUI ce0fb189766649bf7780018b6e11c98e517b1fb9  
**Пути:** `packages/cli-rs/crates/tui/src/terminal/pane.rs:291–345,405–479`

## Причина
The receive loop drains up to64 messages but handles each Binary by enqueue→process immediately; existing coalescing mainly sees resize backlog.

## Минимальная работа и архитектурный срез
Collect consecutive binary messages into bounded 64KiB runs, flush before each nonbinary marker and end, with original handling of large frames.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
for item in drained { match item { Binary(bytes)=>queue_bounded(bytes), marker=>{flush(); handle(marker)} } } flush();
```

## Инварианты, зона и эксперимент
Preserve UTF8/escape split, resize/checkpoint/ready/control order, >64KiB frames and backpressure. Compare 64×1KiB burst and 4MiB resize backlog, parser/screen/scrollback and control order, calls/CPU/paint latency.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 64 consecutive Binary×1KiB, one admitted receive before markers: write/FFI calls64→1 at64KiB cap, bytes unchanged64KiB, coalescing copies up to63KiB extra. One frame/resize-control boundaries unaffected.
