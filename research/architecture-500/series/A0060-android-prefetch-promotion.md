# A0060: Принять уже начатую подгрузку истории вместо повторного запроса

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Android 11f74d3392d860ec3059b56e142a620bb7694d55  
**Пути:** `gpui-lab/src/remote/prefetch.rs:263–308 foreground_with,358–395 prefetch_one`

## Причина
Foreground on cache miss cancels current in-flight even if exact same read-only chat/watch/epoch/cursor/continuation, repeats it.

## Минимальная работа и архитектурный срез
Promote exact owned Step atomically to foreground waiter; consume validated reply once, preserve original deadline/credit.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
if inflight.step == wanted && read_only { promote_exact_waiter(inflight); } else { retire_and_fetch(); }
```

## Инварианты, зона и эксперимент
No wire changes. Race same/diff cursor, complete-before-promotion, malformed/error/timeout/stale, cancel/writes/visit, no unvalidated bytes. Device slow relay, page taps requests/bytes/page-ready and idle controls. Distinct prepaint wake dedupe.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** Exact prefetched1MiB page interrupted after0,5MiB:2→1 requests,1,5→1MiB transferred (−0,5MiB) excl framing under same wanted cursor. Different/stale/canceled fallback unchanged.
