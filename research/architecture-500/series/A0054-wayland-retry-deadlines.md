# A0054: Отменять устаревшие таймеры повторного кадра

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `vendor/gpui-fast-linux/src/linux/wayland/client.rs schedule_frame_retry/schedule_input_frame_retry/schedule_frame_timer(~657–733); window.rs complete_frame/retry_timer_fired/input_frame_retry_fired/arm_input_retry`

## Причина
Each retry creates Timer source; callbacks may be ignored/orphaned when state changed, then drop.

## Минимальная работа и архитектурный срез
Only one live timer per still-relevant surface retry generation; cancel obsolete registration on native callback/close; no global polling.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
struct RetryKey { surface:ObjectId, kind:RetryKind, generation:CallbackGeneration }
retry_deadlines.replace_exact(key, deadline); cancel_if_obsolete(key);
```

## Инварианты, зона и эксперимент
Vendor approval. Preserve first/error retry, no stall occluded, input/ordinary class, no busy spin and callback generation identity. Trace registered/ignored/orphan counts then deterministic races + actual Wayland60–144Hz, native present/input p95, wakeups/CPU. HOLD if negligible.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 60 timer registers,20 obsolete before deadline:60→40 firings,20 ignored callback invocations removed, not necessarily20 distinct OS wakeups. Relevant accepted deadlines unchanged, no current frequency evidence.
