# A0029: Один сигнал подгрузки на изменение спроса области видимости

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Android 11f74d3392d860ec3059b56e142a620bb7694d55  
**Пути:** `gpui-lab/src/ui/transcript.rs:1027–1060; ui/link.rs:357–369`

## Причина
Prepaint repeatedly defers same eligible fill, watch repeats prefetch. Network guard may suppress request but scheduling still happens.

## Минимальная работа и архитектурный срез
Separate viewport demand token with visit/cursor/geometry/scroll revision and threshold transition; dedupe only identical pending scheduler wake.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
if demand != pending_demand { pending_demand = demand; schedule_fill(demand); }
```

## Инварианты, зона и эксперимент
Never suppress actual manual scroll, IME resize, page completion, retry/failure/stale cursor, resumed tail or changed height. Small folded groups, auto-fill, stalled RPC and resized viewport; scheduled wakes/request order exact, CPU/latency.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** Same fill demand persists30 prepaints before progress: duplicate defer callbacks30→1 (−29). Existing scheduler may already reject duplicate RPC; no network savings claimed.
