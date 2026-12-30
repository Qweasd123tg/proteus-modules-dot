# A0071: Будить SDK по завершении HTTP, а не каждые 40 мс

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Extensions 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb  
**Пути:** `sdk/src/host.rs run/poll_views/tick_http_reads (77a62e04…); sdk/src/host/background_http.rs Reads (f26166d7…); http_worker.rs Slot (f728a304…)`

## Причина
A pending GET forces HTTP_POLL=40ms and scans routes/cache/pending/waiters even while no completion.

## Минимальная работа и архитектурный срез
Completion-driven bounded notifications on same protocol wait channel; only cache expiry and real plugin timers remain deadlines.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
enum Wakeup { Input(Incoming), ReadReady(ReadGeneration), CapacityAvailable }
// worker releases permit before capacity wake; coalesce without blocking
```

## Инварианты, зона и эксперимент
SDK internal research, approval if public API changes. Preserve stdin FIFO/frame permits, retired results, subscriber order, strict budget/error/retry/TTL/fairness. 4 blocked reads ×1/6 sessions,10s latency, zero-read control; idle wakeups/syscalls/CPU/p95 and exact event/cancel ordering.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 10s stalled GET,40ms poll with no input/deadlines:~250 poll rounds→0 before completion, ≤4 completion notifications + needed capacity wakes; up to1000 pending probes avoided model. Actual CPU/wakes unknown.
