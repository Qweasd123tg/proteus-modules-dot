# A0072: Не удерживать очередь распарсенных JSON DOM

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Extensions 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb  
**Пути:** `sdk/src/host/inbox.rs Incoming/start (7d370d7f…); sdk/src/host.rs run/handle_message`

## Причина
Producer parses each admitted 32MiB-bounded encoded frame into expanded Value before queuing; stalled handler retains several much larger DOMs.

## Минимальная работа и архитектурный срез
Queue encoded owned frame with same byte permit; decode once immediately before handler, release raw while permit remains through prune.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
struct Incoming { frame:Vec<u8>, permit: FramePermit }
let event=decode(&incoming.frame)?; drop(incoming.frame); handle(event, incoming.permit);
```

## Инварианты, зона и эксперимент
SDK internal, no wire change. Preserve malformed log/error order/EOF, admission, processing and no accidental disconnect. 2/8/128 frames many short keys +16MiB, stalled HTTP handler and idle one-frame control (extra copy may regress), compare queued/drained PSS and p95.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 8×4MiB admitted frames (one active) under32MiB permits:7 queued expanded DOMs→0, replaced with28MiB raw encoded. One active DOM and ≤16MiB raw read-ahead remain, parse count unchanged; memory difference requires decoded DOM measurement, raw copy idle control.
